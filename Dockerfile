FROM python:3.12-slim-trixie

# ffmpeg – для конвертації в mp3 і обкладинок; nodejs – JS-рантайм для yt-dlp (YouTube)
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg nodejs ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
ENV PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["python", "songs_music.py"]
