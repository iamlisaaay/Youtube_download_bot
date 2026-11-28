FROM python:3.12-slim-trixie

# ffmpeg – конвертація в mp3 і обкладинки;
# quickjs – JS-рантайм, яким yt-dlp розв'язує захист YouTube.
# QuickJS бере ~170 МБ пам'яті проти ~300 МБ у Deno – на free Render (512 МБ) це важливо.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg quickjs ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    MALLOC_ARENA_MAX=2

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["python", "songs_music.py"]
