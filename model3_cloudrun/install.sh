#!/usr/bin/env bash
set -euo pipefail

PYTHON_BIN="${UV_PROJECT_ENVIRONMENT}/bin/python"

echo "=== INSTALL REQUIREMENTS ==="
uv pip install --python "$PYTHON_BIN" -r requirements.txt

echo "=== REMOVE STANDARD OPENCV ==="
uv pip uninstall --python "$PYTHON_BIN" opencv-python opencv-contrib-python || true

echo "=== INSTALL HEADLESS OPENCV ==="
uv pip install --python "$PYTHON_BIN" --no-deps --force-reinstall opencv-contrib-python-headless==5.0.0.93

echo "=== VERIFY OPENCV ==="
"$PYTHON_BIN" -c "import cv2; print('OpenCV:', cv2.__version__)"
