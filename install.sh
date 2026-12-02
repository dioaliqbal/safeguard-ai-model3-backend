#!/usr/bin/env bash
set -euo pipefail

# Cari lokasi requirements.txt
if [ -f "model3_cloudrun/requirements.txt" ]; then
    APP_DIR="model3_cloudrun"
elif [ -f "requirements.txt" ]; then
    APP_DIR="."
else
    echo "ERROR: requirements.txt tidak ditemukan"
    exit 1
fi

# Gunakan Python environment milik Vercel
PYTHON_BIN="${UV_PROJECT_ENVIRONMENT}/bin/python"

echo "=== INSTALL DEPENDENCIES ==="
uv pip install --python "$PYTHON_BIN" -r "$APP_DIR/requirements.txt"

echo "=== REMOVE OPENCV STANDARD ==="
uv pip uninstall --python "$PYTHON_BIN" opencv-python opencv-contrib-python || true

echo "=== INSTALL OPENCV HEADLESS ==="
uv pip install --python "$PYTHON_BIN" --no-deps --force-reinstall "opencv-contrib-python-headless==5.0.0.93"

echo "=== TEST OPENCV ==="
"$PYTHON_BIN" -c "import cv2; print('OpenCV version:', cv2.__version__)"
