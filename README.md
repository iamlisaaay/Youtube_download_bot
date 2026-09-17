\# Telegram Music Downloader Bot





\---



\## Key Features



\* \*\*YouTube Music Search:\*\* Fast inline search powered by `ytmusicapi` filtered specifically for songs.

\* \*\*Pagination Support:\*\* Browse through extended search results cleanly using inline keyboard pagination.

\* \*\*Smart Metadata Cleaning:\*\* Automatically strips junk tags (like "Official Music Video", "Audio", "MV") from track titles to format clean `Artist - Title` metadata.

\* \*\*Thumbnail Extraction:\*\* Extracts and embeds track thumbnails as audio covers.

\* \*\*Cloud Caching System:\*\* Automatically caches downloaded tracks into a private Telegram channel to instantly serve subsequent requests without re-downloading.

\* \*\*Broadcast Tool:\*\* Built-in admin command to send announcements to all active bot users.

\* \*\*Manual Cache Manager:\*\* Allows admins to manually bind audio files to specific YouTube video IDs.



\---



\## Tech Stack



\* \*\*Language:\*\* Python 3.10+

\* \*\*Telegram Framework:\*\* Aiogram 3.x

\* \*\*Media Processing:\*\* `yt-dlp`, `ytmusicapi`, FFmpeg

\* \*\*Data Storage:\*\* JSON-based state persistence via a private Telegram channel



\---



\## Installation \& Setup



\### 1. Prerequisites

Ensure you have \*\*Python 3.10+\*\* and \*\*FFmpeg\*\* installed on your system. FFmpeg must be accessible via your system's PATH (or place `ffmpeg.exe` / `ffprobe.exe` in the project root).



\### 2. Clone the Repository

```bash

git clone \[https://github.com/iamlisaaay/telegram-music-downloader-bot.git](https://github.com/iamlisaaay/telegram-music-downloader-bot.git)

cd telegram-music-downloader-bot

