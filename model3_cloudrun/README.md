# SAFEGUARD AI - Model 3 (Cloud Run)

Backend FastAPI untuk Model 3 (HOG+LBP + Facial Landmark MediaPipe -> GA -> KNN). Output dua konfigurasi sekaligus:
C-lama dan C-netral (nama konfigurasi asli ada di `model_config.json`). Tidak ada pelatihan di sini; hanya inference.

## Isi
main.py, sgc2.py, sgc_hybrid.py, models/ (2 model joblib, face_landmarker.task, geometry_median.npy), model_config.json, Dockerfile, requirements.txt.

## Endpoint
- `GET /health` : status backend dan model.
- `POST /predict` : unggah satu gambar (`file`), opsional `?annotate=true&quality=70`.
- `WS /ws/predict` : kirim frame JPEG biner; balasan JSON. Query: `annotate=1` (sertakan gambar anotasi base64), `quality=70`.

## Uji lokal (opsional, butuh Docker)
    docker build -t safeguard-model3 .
    docker run --rm -p 8080:8080 -e PORT=8080 -e ALLOWED_ORIGINS="*" safeguard-model3
    curl http://localhost:8080/health
    curl -F "file=@foto.jpg" "http://localhost:8080/predict?annotate=false"

## Deploy ke Cloud Run
    gcloud auth login
    gcloud config set project ID_PROYEK_ANDA
    gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com
    cd model3_cloudrun
    gcloud run deploy safeguard-model3 --source . --region asia-southeast2 \
      --memory 2Gi --cpu 2 --concurrency 2 --timeout 3600 --min-instances 0 --max-instances 2 \
      --allow-unauthenticated --set-env-vars ALLOWED_ORIGINS=https://ALAMAT-WEBSITE-ANDA

- `ALLOWED_ORIGINS`: daftar origin dipisah koma. Kosong = semua origin browser ditolak. `*` hanya untuk uji sementara.
  Origin sebenarnya terlihat di DevTools (tab Network, header `Origin`).
- `--allow-unauthenticated` membuat layanan publik. Untuk akses terbatas, hapus opsi ini dan atur IAM.
- WebSocket di Cloud Run berakhir saat timeout permintaan (maks 60 menit): klien perlu reconnect.
- `--min-instances 0` berarti ada cold start (pemuatan model beberapa detik). Naikkan ke 1 jika perlu, dengan biaya tambahan.
- Alamat setelah deploy, contoh: `https://safeguard-model3-xxxxx-et.a.run.app`
  - Health: `https://safeguard-model3-xxxxx-et.a.run.app/health`
  - WebSocket: `wss://safeguard-model3-xxxxx-et.a.run.app/ws/predict?annotate=1&quality=70` (wajib `wss://` dari halaman HTTPS)

## Contoh klien (website)
    const ws = new WebSocket('wss://SERVICE_URL/ws/predict?annotate=1&quality=70');
    const vid = document.querySelector('video'), cv = document.createElement('canvas'); cv.width = 640; cv.height = 480;
    let busy = false;
    function sendFrame() {
      if (busy || ws.readyState !== 1) return; busy = true;
      cv.getContext('2d').drawImage(vid, 0, 0, 640, 480);
      cv.toBlob(b => ws.send(b), 'image/jpeg', 0.7);
    }
    ws.onopen = sendFrame;
    ws.onmessage = e => { const r = JSON.parse(e.data); busy = false;
      // r.status: "OK" | "TIDAK TERDETEKSI"; r.c_lama / r.c_netral: {label, vote_ratio, mean_distance}
      // r.image_jpeg_base64 -> 'data:image/jpeg;base64,' + r.image_jpeg_base64
      sendFrame(); };

## Contoh balasan
    {"status":"OK","c_lama":{"config":"L_hyb_none","label":"HELMET","vote_ratio":0.8,"mean_distance":12.3},
     "c_netral":{"config":"N_hyb_none","label":"NO_HELMET","vote_ratio":1.0,"mean_distance":9.1},
     "face_box":[..],"roi_boxes":{"c_lama":[..],"c_netral":[..]},"landmarks":{"eyeL_out":[x,y],"...":[]},
     "frame_size":[640,480],"timing_ms":{"landmark":17,"features":14,"knn":4,"total_server":40},"frame_index":1,"fps_server":25.0}

## Catatan penting
- Tanpa wajah/landmark: `status = "TIDAK TERDETEKSI"`, tidak ada prediksi (tidak pernah otomatis HELMET). Pada tampak samping/belakang ini sering terjadi.
- ROI C-lama adalah perkiraan (rasio median dari data train), bukan anotasi manual. Hasil di webcam bukan evaluasi model.
- Model dilatih pada data satu subjek; generalisasi ke pekerja lain belum terbukti. `vote_ratio` bukan probabilitas.
- Frame tidak disimpan. Tidak ada secret dalam paket ini.
- FPS bergantung pada jaringan; `fps_server` hanya kecepatan proses di server.
