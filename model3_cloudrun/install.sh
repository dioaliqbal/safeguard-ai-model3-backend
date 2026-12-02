#!/usr/bin/env bash
set -euo pipefail

PYTHON_BIN="${UV_PROJECT_ENVIRONMENT}/bin/python"

echo "=== INSTALL REQUIREMENTS ==="
uv pip install --python "$PYTHON_BIN" -r requirements.txt

echo "=== REMOVE STANDARD OPENCV ==="
uv pip uninstall --python "$PYTHON_BIN" opencv-python opencv-contrib-python || true

echo "=== INSTALL HEADLESS OPENCV ==="
uv pip install --python "$PYTHON_BIN" --no-deps --force-reinstall opencv-contrib-python-headless==5.0.0.93

echo "=== COPY SCIKIT-IMAGE STUBS ==="
"$PYTHON_BIN" - <<'PY'
from pathlib import Path
import importlib.util
import shutil

spec = importlib.util.find_spec("skimage")
if spec is None or spec.origin is None:
    raise RuntimeError("scikit-image tidak ditemukan")

source = Path(spec.origin).parent
destination = Path("_skimage_stubs") / "skimage"

if destination.exists():
    shutil.rmtree(destination)

count = 0

for file in source.rglob("*.pyi"):
    relative = file.relative_to(source)
    target = destination / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(file, target)
    count += 1

print(f"Copied {count} stub files to {destination}")

if count == 0:
    raise RuntimeError("Tidak ada file .pyi yang berhasil disalin")
PY

echo "=== VERIFY OPENCV AND SCIKIT-IMAGE ==="
"$PYTHON_BIN" -c "import cv2; from skimage.feature import hog, local_binary_pattern; print('OpenCV:', cv2.__version__); print('HOG and LBP imports OK')"
