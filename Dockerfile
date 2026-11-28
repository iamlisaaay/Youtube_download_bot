FROM python:3.12-slim-trixie

# ffmpeg – для конвертації в mp3 і обкладинок
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Deno – JS-рантайм, яким yt-dlp розв'язує захист YouTube
# (Node з Debian застарий: yt-dlp потребує Node 22+ або Deno 2.3+)
COPY --from=denoland/deno:bin-2.5.6 /deno /usr/local/bin/deno

WORKDIR /app
ENV PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["python", "songs_music.py"]
