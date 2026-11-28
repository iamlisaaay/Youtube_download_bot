from ytmusicapi import YTMusic
from yt_dlp import YoutubeDL
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputMediaDocument,
    Message,
)
from aiogram.filters import Command, CommandStart
from aiogram import Bot, Dispatcher, F
import asyncio
import io
import json
import os
import re
import shutil
import traceback
from aiohttp import web
from dotenv import load_dotenv
load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
CACHE_CHANNEL_ID = os.getenv("CACHE_CHANNEL_ID")
ADMIN_ID = int(os.getenv("ADMIN_ID", 0))

DOWNLOADS_DIR = "downloads"
RESULTS_PER_PAGE = 5
COOKIES_FILE = "cookies.txt"
# Render кладе Secret Files у /etc/secrets (лише читання), а yt-dlp
# перезаписує cookies після кожного завантаження – тому копіюємо локально.
SECRET_COOKIES = "/etc/secrets/cookies.txt"
# ================================================

if os.path.exists(SECRET_COOKIES):
    shutil.copy(SECRET_COOKIES, COOKIES_FILE)

ytmusic = YTMusic()
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
user_searches = {}
download_lock = asyncio.Lock()


async def get_db_from_telegram() -> dict:
    try:
        chat = await bot.get_chat(CACHE_CHANNEL_ID)
        if chat.pinned_message and chat.pinned_message.document:
            file_id = chat.pinned_message.document.file_id
            file_info = await bot.get_file(file_id)
            downloaded_file = await bot.download_file(file_info.file_path)
            json_text = downloaded_file.read().decode("utf-8")
            data = json.loads(json_text)
            if "tracks" not in data:
                # Міграція старої структури
                return {"tracks": data, "users": []}
            return data
    except Exception as e:
        print(f"Помилка зчитування бази з ТГ: {e}")
    return {"tracks": {}, "users": []}


async def save_db_to_telegram(db_data: dict):
    json_bytes = json.dumps(db_data, ensure_ascii=False).encode("utf-8")
    virtual_file = BufferedInputFile(json_bytes, filename="db.json")
    chat = await bot.get_chat(CACHE_CHANNEL_ID)

    if chat.pinned_message and chat.pinned_message.document:
        media = InputMediaDocument(media=virtual_file)
        await bot.edit_message_media(
            media=media,
            chat_id=CACHE_CHANNEL_ID,
            message_id=chat.pinned_message.message_id,
        )
    else:
        msg = await bot.send_document(chat_id=CACHE_CHANNEL_ID, document=virtual_file)
        await bot.pin_chat_message(chat_id=CACHE_CHANNEL_ID, message_id=msg.message_id)


async def register_user(user_id: int):

    db = await get_db_from_telegram()
    if user_id not in db["users"]:
        db["users"].append(user_id)
        await save_db_to_telegram(db)


def clean_audio_metadata(raw_title: str, uploader: str):
    clean_title = re.sub(
        r"(?i)[\[\(].*?(official|music video|lyric|audio|mv|visualizer|video).*?[\]\)]",
        "",
        raw_title,
    ).strip()

    parts = re.split(r"\s+[-–—]\s+", clean_title, maxsplit=1)
    if len(parts) == 2:
        artist, title = parts[0].strip(), parts[1].strip()
    else:
        # Авто-канали YouTube Music називаються «Виконавець - Topic»
        artist = re.sub(r"(?i)\s*[-–—]\s*topic$", "", uploader).strip()
        title = clean_title.strip()

    if title.lower().startswith(artist.lower()):
        title = title[len(artist):].strip("-–—: ")

    return artist or "Unknown Artist", title or "Unknown Title"


def make_filename(artist: str, title: str) -> str:
    # «Виконавець - Трек.mp3» без символів, заборонених у назвах файлів
    name = f"{artist} - {title}" if artist != "Unknown Artist" else title
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "", name).strip(" .")
    return (name[:120] or "track") + ".mp3"


def search_youtube(query: str, limit: int = 15):
    try:
        results = ytmusic.search(query, filter="songs", limit=limit)
        valid_videos = []
        for item in results:
            vid = item.get("videoId")
            if vid and len(vid) == 11:
                artists = item.get("artists", [])
                artist_name = artists[0]["name"] if artists else "Unknown"
                title = item.get("title", "Unknown")
                valid_videos.append({
                    "id": vid,
                    "title": f"{artist_name} - {title}",
                    "uploader": artist_name,
                })
        return valid_videos
    except Exception as e:
        print(f"Помилка пошуку ytmusicapi: {e}")
        return []


def download_audio(video_id: str):
    os.makedirs(DOWNLOADS_DIR, exist_ok=True)
    out_tmpl = f"{DOWNLOADS_DIR}/{video_id}.%(ext)s"

    ydl_opts = {
        "format": "ba/b",
        "writethumbnail": True,
        "cookiefile": "cookies.txt",
        "js_runtimes": {"quickjs": {}, "node": {}},
        "remote_components": ["ejs:github"],
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            },
            {
                "key": "FFmpegThumbnailsConvertor",
                "format": "jpg",
            },
        ],
        "outtmpl": out_tmpl,
        "quiet": True,
    }
    if not os.path.exists(COOKIES_FILE):
        ydl_opts.pop("cookiefile")

    with YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(video_id, download=True)
        raw_title = info.get("title", "")
        uploader = info.get("uploader", "")

    mp3_path = f"{DOWNLOADS_DIR}/{video_id}.mp3"
    jpg_path = f"{DOWNLOADS_DIR}/{video_id}.jpg"
    webp_path = f"{DOWNLOADS_DIR}/{video_id}.webp"

    thumb_path = jpg_path if os.path.exists(jpg_path) else (
        webp_path if os.path.exists(webp_path) else None)

    return {
        "mp3_path": mp3_path,
        "jpg_path": thumb_path,
        "webp_path": webp_path,
        "raw_title": raw_title,
        "uploader": uploader,
    }


def get_search_keyboard(chat_id: int, page: int = 0):
    results = user_searches.get(chat_id, [])
    start_idx = page * RESULTS_PER_PAGE
    end_idx = start_idx + RESULTS_PER_PAGE
    page_results = results[start_idx:end_idx]

    keyboard = []
    for entry in page_results:
        title = entry.get("title", "Невідома назва")
        vid = entry.get("id")
        btn_text = title if len(title) < 60 else title[:57] + "..."
        keyboard.append([InlineKeyboardButton(
            text=btn_text, callback_data=f"dl_{vid}")])

    nav_buttons = []
    if page > 0:
        nav_buttons.append(InlineKeyboardButton(
            text="⬅️ Назад", callback_data=f"page_{page-1}"))
    if end_idx < len(results):
        nav_buttons.append(InlineKeyboardButton(
            text="Вперед ➡️", callback_data=f"page_{page+1}"))

    if nav_buttons:
        keyboard.append(nav_buttons)

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


@dp.message(CommandStart())
async def cmd_start(message: Message):
    await register_user(message.from_user.id)
    await message.answer("Привіт! Напиши мені назву пісні, і я знайду її для тебе на YouTube Music.")


@dp.message(Command("broadcast"))
async def cmd_broadcast(message: Message):
    if message.from_user.id != ADMIN_ID:
        return

    text_to_send = message.text.replace("/broadcast", "", 1).strip()
    if not text_to_send:
        await message.answer("⚠️ Вкажи текст після команди. Приклад:\n`/broadcast Оновлено функціонал!`", parse_mode="Markdown")
        return

    db = await get_db_from_telegram()
    users = db.get("users", [])
    if not users:
        await message.answer("База користувачів порожня.")
        return

    status_msg = await message.answer(f"⏳ Починаю розсилку на {len(users)} користувачів...")
    sent, blocked = 0, 0

    for uid in users:
        try:
            await bot.send_message(chat_id=uid, text=text_to_send)
            sent += 1
            await asyncio.sleep(0.05)  # Захист від Telegram flood limits
        except Exception:
            blocked += 1

    await status_msg.edit_text(f"✅ Розсилку завершено!\n\nОтримали: {sent}\nЗаблокували бота / помилка: {blocked}")


@dp.message(F.text)
async def process_search(message: Message):
    await register_user(message.from_user.id)
    query = message.text
    processing_msg = await message.answer("Шукаю в YouTube Music...")

    results = await asyncio.to_thread(search_youtube, query, limit=25)
    if not results:
        await processing_msg.edit_text("На жаль, нічого не знайдено. Спробуйте інший запит.")
        return

    user_searches[message.chat.id] = results
    markup = get_search_keyboard(message.chat.id, page=0)
    await processing_msg.edit_text("Ось що я знайшов. Оберіть потрібну пісню:", reply_markup=markup)


@dp.callback_query(F.data.startswith("page_"))
async def process_page(callback: CallbackQuery):
    page = int(callback.data.split("_")[1])
    if callback.message.chat.id not in user_searches:
        await callback.answer("Результати пошуку застаріли. Напишіть назву пісні ще раз.", show_alert=True)
        return

    markup = get_search_keyboard(callback.message.chat.id, page=page)
    await callback.message.edit_reply_markup(reply_markup=markup)
    await callback.answer()


@dp.callback_query(F.data.startswith("dl_"))
async def process_download(callback: CallbackQuery):
    video_id = callback.data[3:]
    await callback.answer()

    db = await get_db_from_telegram()
    tracks = db.get("tracks", {})

    if video_id in tracks:
        await bot.send_audio(chat_id=callback.from_user.id, audio=tracks[video_id], caption="Готово!")
        return

    if download_lock.locked():
        status_msg = await bot.send_message(callback.from_user.id, "⏳ Інша пісня ще обробляється, ти в черзі...")
    else:
        status_msg = await bot.send_message(callback.from_user.id, "⬇️ Завантажую та обробляю аудіо...")

    try:
        # По одному завантаженню за раз: на free Render лише 512 МБ пам'яті
        async with download_lock:
            if status_msg.text.startswith("⏳"):
                await status_msg.edit_text("⬇️ Завантажую та обробляю аудіо...")
            info = await asyncio.to_thread(download_audio, video_id)
        mp3_path = info["mp3_path"]
        jpg_path = info["jpg_path"]
        webp_path = info["webp_path"]

        artist, title = clean_audio_metadata(
            info["raw_title"], info["uploader"])
        audio_file = FSInputFile(
            mp3_path, filename=make_filename(artist, title))
        thumb_file = FSInputFile(jpg_path) if jpg_path else None

        cache_msg = await bot.send_audio(
            chat_id=CACHE_CHANNEL_ID,
            audio=audio_file,
            title=title,
            performer=artist,
            thumbnail=thumb_file,
        )
        new_file_id = cache_msg.audio.file_id

        # Свіжа копія бази: поки качали, інші пісні могли додатися
        db = await get_db_from_telegram()
        db.setdefault("tracks", {})[video_id] = new_file_id
        await save_db_to_telegram(db)

        await bot.send_audio(chat_id=callback.from_user.id, audio=new_file_id, caption="Готово!")
        await status_msg.delete()

        for p in (mp3_path, jpg_path, webp_path):
            if p and os.path.exists(p):
                os.remove(p)

    except Exception as e:
        traceback.print_exc()
        await status_msg.edit_text(f"❌ Сталася помилка: {e}")


@dp.message(F.audio)
async def manual_cache_audio(message: Message):
    video_id = message.caption
    if not video_id or len(video_id) != 11:
        await message.answer("❌ Вкажіть рівно 11 символів ID відео з YouTube у підписі до файлу.")
        return

    file_id = message.audio.file_id
    status = await message.answer("⏳ Оновлюю базу даних...")

    db = await get_db_from_telegram()
    db.setdefault("tracks", {})[video_id] = file_id
    await save_db_to_telegram(db)

    await bot.send_audio(
        chat_id=CACHE_CHANNEL_ID,
        audio=file_id,
        caption=f"Ручне додавання: {video_id}",
    )
    await status.edit_text(f"Готово! Пісню прив'язано до ID `{video_id}`.")


async def health(request: web.Request) -> web.Response:
    return web.Response(text="ok")


async def start_health_server():
    # Render (Web Service) чекає відкритий порт; цей же URL пінгує
    # UptimeRobot / cron-job.org, щоб free-інстанс не засинав.
    app = web.Application()
    app.router.add_get("/", health)
    app.router.add_get("/health", health)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.getenv("PORT", 10000))
    await web.TCPSite(runner, "0.0.0.0", port).start()
    print(f"Health-сервер слухає порт {port}")


async def main():
    await start_health_server()
    print("Бот запущений і готовий до роботи!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
