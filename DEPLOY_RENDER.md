# Деплой на Render (free)

Бот працює через long polling, а поруч піднімається маленький HTTP-сервер
(`/` і `/health`) – Render бачить відкритий порт, а зовнішній пінг не дає
free-інстансу заснути.

## 1. Сервіс

1. Render → **New** → **Web Service** → підключити GitHub і обрати репозиторій.
2. **Language / Runtime:** Docker (Render сам знайде `Dockerfile`; там ffmpeg і Node.js для yt-dlp).
3. **Instance Type:** Free.
4. **Environment Variables:**
   - `BOT_TOKEN` – токен від @BotFather
   - `CACHE_CHANNEL_ID` – ID приватного каналу-кешу (бот має бути там адміном)
   - `ADMIN_ID` – твій Telegram ID
   - `PORT` задавати не треба – Render підставляє його сам.
5. **Advanced → Health Check Path:** `/health`.
6. (Бажано) **Secret Files:** файл `cookies.txt` з cookies YouTube – без нього
   YouTube часто блокує завантаження з серверних IP («Sign in to confirm you're not a bot»).
   Код сам скопіює його з `/etc/secrets/cookies.txt`.

Замість ручного налаштування можна **New → Blueprint** – тоді все візьметься з `render.yaml`,
а значення змінних Render попросить ввести.

## 2. Щоб не засинав

Free-сервіс засинає після 15 хв без вхідних HTTP-запитів. Пінгуй
`https://<назва-сервісу>.onrender.com/health` кожні 5–14 хв:

- **UptimeRobot** – New Monitor → HTTP(s) → URL вище → інтервал 5 хв;
- або **cron-job.org** – Create cronjob → URL вище → Every 14 minutes;
- запасний варіант – `.github/workflows/keepalive.yml` (потрібен секрет репо `PING_URL`).

Free-план дає 750 год/міс на акаунт – вистачає на один сервіс, що працює цілодобово.
