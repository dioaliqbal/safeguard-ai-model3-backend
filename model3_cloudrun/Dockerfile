FROM python:3.12-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
# mediapipe membawa opencv-contrib-python (non-headless): singkirkan, lalu pasang ulang versi headless
RUN pip install -r requirements.txt \
 && pip uninstall -y opencv-python opencv-contrib-python \
 && pip install --no-deps --force-reinstall "opencv-contrib-python-headless~=5.0.0"
COPY . .
ENV PORT=8080
CMD exec uvicorn main:app --host 0.0.0.0 --port ${PORT} --workers 1
