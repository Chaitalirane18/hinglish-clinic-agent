FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 HF_HOME=/models/hf PIPER_MODEL_DIR=/models/piper
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg espeak-ng libespeak1 curl \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
COPY requirements.txt .
RUN pip install -r requirements.txt

# Piper voice (best effort: if the download fails the service falls back to pyttsx3/espeak).
RUN mkdir -p /models/piper && \
    (curl -fsSL -o /models/piper/en_US-lessac-medium.onnx https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx && \
     curl -fsSL -o /models/piper/en_US-lessac-medium.onnx.json https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx.json) \
    || echo "WARN: piper voice download failed, TTS will use pyttsx3"

COPY app ./app
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=20s --retries=5 CMD curl -fsS http://localhost:8000/health || exit 1
# Whisper weights are downloaded on first /stt call into the hf-cache volume.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
