"""SAFEGUARD AI - Model 3 (Hybrid HOG+LBP + Facial Landmark -> GA -> KNN). Backend FastAPI untuk Cloud Run.
Tidak menyimpan frame. Skor vote_ratio BUKAN probabilitas terkalibrasi."""
import os, json, time, base64, asyncio, threading
from pathlib import Path
from contextlib import asynccontextmanager

import numpy as np
import cv2
import joblib
from fastapi import FastAPI, WebSocket, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware

import sgc2
import sgc_hybrid as H

BASE = Path(__file__).resolve().parent
NOT_DET = "TIDAK TERDETEKSI"
FRAME_W, FRAME_H = 640, 480
MAX_BYTES = int(os.getenv("MAX_FRAME_BYTES", "2000000"))
ALLOWED = [o.strip().rstrip("/") for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o.strip()]
FONT = cv2.FONT_HERSHEY_SIMPLEX
COL = {"HELMET": (0, 200, 0), "NO_HELMET": (0, 0, 255)}


class Engine:
    def __init__(self, base=BASE):
        base = Path(base)
        self.cfg = json.load(open(base / "model_config.json", encoding="utf-8"))
        self.names = self.cfg["selected_configs"]
        self.models = {"L": joblib.load(base / self.cfg["files"]["C_lama"]), "N": joblib.load(base / self.cfg["files"]["C_netral"])}
        self.median = np.load(base / self.cfg["files"]["geometry_median"]).astype(np.float32)
        assert self.median.shape == (self.cfg["dims"]["geometry"],)
        self.ratios = self.cfg["roi_ratios"]
        self.lm = sgc2.LM("tasks", task_model=base / self.cfg["files"]["face_landmarker"])
        self.lock = threading.Lock()                    # FaceLandmarker tidak aman untuk pemakaian paralel
        self.predict(np.full((FRAME_H, FRAME_W, 3), 128, np.uint8))   # pemanasan

    def predict(self, img):
        with self.lock:
            t0 = time.perf_counter()
            pts, fbox = self.lm(img)
            t_lm = (time.perf_counter() - t0) * 1000
            res = {"status": NOT_DET, "c_lama": None, "c_netral": None, "face_box": None, "roi_boxes": None, "landmarks": None,
                   "frame_size": [FRAME_W, FRAME_H], "timing_ms": {"landmark": round(t_lm, 1), "features": 0.0, "knn": 0.0}}
            if pts is None:
                res["reason"] = "wajah_tidak_terdeteksi"; return res
            geo = sgc2.geo_features(pts)
            geo = np.where(np.isnan(geo), self.median, geo).astype(np.float32)
            bN = sgc2.expand(fbox, self.ratios["N"]); bL = sgc2.expand(fbox, self.ratios["L"])
            roiN, roiL = sgc2.crop(img, bN), sgc2.crop(img, bL)
            if min(roiN.shape[:2]) < sgc2.MIN_BOX or min(roiL.shape[:2]) < sgc2.MIN_BOX:
                res["reason"] = "roi_terlalu_kecil"; return res
            t1 = time.perf_counter()
            vis = {"L": sgc2.feat_A(roiL), "N": sgc2.feat_top(roiN)}
            t_feat = (time.perf_counter() - t1) * 1000
            t2 = time.perf_counter(); out = {}
            for k in ("L", "N"):
                x = np.hstack([vis[k], geo])[None, :].astype(np.float32)
                pred, vote, md, _ = H.predict_model(self.models[k], x)
                out[k] = {"config": self.names["C_lama" if k == "L" else "C_netral"], "label": sgc2.LABELS[int(pred[0])],
                          "vote_ratio": round(float(vote[0]), 4), "mean_distance": round(float(md[0]), 4)}
            t_knn = (time.perf_counter() - t2) * 1000
            res.update(status="OK", c_lama=out["L"], c_netral=out["N"], face_box=[round(float(v), 1) for v in fbox],
                       roi_boxes={"c_lama": [round(float(v), 1) for v in bL], "c_netral": [round(float(v), 1) for v in bN]},
                       landmarks={n: [round(float(p[0]), 1), round(float(p[1]), 1)] for n, p in zip(sgc2.SEM, pts)})
            res["timing_ms"].update(features=round(t_feat, 1), knn=round(t_knn, 1))
            return res


ENGINE = None


def annotate(img, res, quality):
    vis = img.copy()
    if res["status"] != "OK":
        cv2.putText(vis, NOT_DET, (10, 30), FONT, 0.9, (0, 165, 255), 2)
    else:
        fx1, fy1, fx2, fy2 = [int(v) for v in res["face_box"]]
        cv2.rectangle(vis, (fx1, fy1), (fx2, fy2), (255, 0, 255), 2)
        for key, c in (("c_lama", (255, 120, 0)), ("c_netral", (0, 215, 255))):
            b = [int(v) for v in res["roi_boxes"][key]]; cv2.rectangle(vis, (b[0], b[1]), (b[2], b[3]), c, 2)
        for p in res["landmarks"].values(): cv2.circle(vis, (int(p[0]), int(p[1])), 3, (0, 255, 255), -1)
        y = 24
        for key, name in (("c_lama", "C-lama (perkiraan)"), ("c_netral", "C-netral")):
            r = res[key]; cv2.putText(vis, f"{name}: {r['label']} ({r['vote_ratio']:.2f})", (10, y), FONT, 0.6, COL[r["label"]], 2); y += 26
    ok, buf = cv2.imencode(".jpg", vis, [cv2.IMWRITE_JPEG_QUALITY, int(quality)])
    return base64.b64encode(buf.tobytes()).decode()


def process_bytes(data, do_annotate=False, quality=70):
    t0 = time.perf_counter()
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        return {"error": "gambar_tidak_valid"}
    if img.shape[:2] != (FRAME_H, FRAME_W):
        img = cv2.resize(img, (FRAME_W, FRAME_H))
    res = ENGINE.predict(img)
    if do_annotate:
        res["image_jpeg_base64"] = annotate(img, res, quality)
    res["timing_ms"]["total_server"] = round((time.perf_counter() - t0) * 1000, 1)
    return res


def origin_allowed(origin):
    if origin is None: return True                      # klien non-browser (curl, skrip) tidak mengirim Origin
    return "*" in ALLOWED or origin.rstrip("/") in ALLOWED


@asynccontextmanager
async def lifespan(app):
    global ENGINE
    ENGINE = Engine(BASE)
    yield


app = FastAPI(title="SAFEGUARD AI - Model 3", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=ALLOWED, allow_methods=["GET", "POST"], allow_headers=["*"])


@app.get("/health")
def health():
    if ENGINE is None:
        raise HTTPException(503, "model belum dimuat")
    return {"status": "ok", "models": ENGINE.names, "labels": ENGINE.cfg["labels"], "n_features_selected": ENGINE.cfg["n_features_selected"],
            "allowed_origins": ALLOWED, "versions": ENGINE.cfg["versions"], "notes": ENGINE.cfg["notes"]}


@app.post("/predict")
async def predict(file: UploadFile = File(...), annotate: bool = False, quality: int = 70):
    data = await file.read()
    if len(data) > MAX_BYTES: raise HTTPException(413, "gambar terlalu besar")
    if ENGINE is None: raise HTTPException(503, "model belum dimuat")
    res = await asyncio.get_running_loop().run_in_executor(None, process_bytes, data, annotate, quality)
    if "error" in res: raise HTTPException(400, res["error"])
    return res


@app.websocket("/ws/predict")
async def ws_predict(ws: WebSocket):
    if not origin_allowed(ws.headers.get("origin")):
        await ws.close(code=1008); return
    await ws.accept()
    do_annotate = ws.query_params.get("annotate", "0") == "1"
    quality = int(ws.query_params.get("quality", "70"))
    loop = asyncio.get_running_loop(); ema = None; n = 0
    try:
        while True:                                     # satu frame diproses sampai selesai sebelum frame berikutnya dibaca
            msg = await ws.receive()
            if msg["type"] == "websocket.disconnect": break
            data = msg.get("bytes")
            if data is None:
                if msg.get("text") == "ping": await ws.send_json({"pong": True})
                continue
            if ENGINE is None: await ws.send_json({"error": "model_belum_dimuat"}); continue
            if len(data) > MAX_BYTES: await ws.send_json({"error": "frame_terlalu_besar"}); continue
            res = await loop.run_in_executor(None, process_bytes, data, do_annotate, quality)
            if "timing_ms" in res:
                t = res["timing_ms"]["total_server"]; ema = t if ema is None else 0.8 * ema + 0.2 * t; n += 1
                res["frame_index"] = n; res["fps_server"] = round(1000.0 / ema, 2)
            await ws.send_json(res)
    except Exception:
        pass
