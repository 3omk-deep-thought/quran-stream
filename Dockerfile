FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY server.py bg.b64 ./
RUN base64 -d bg.b64 > bg.jpg
ENV PORT=80
EXPOSE 80
CMD ["python", "server.py"]
