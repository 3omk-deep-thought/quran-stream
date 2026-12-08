FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY server.py bg.b64 /app/
RUN base64 -d /app/bg.b64 > /app/bg.jpg
CMD ["python", "-u", "/app/server.py"]
