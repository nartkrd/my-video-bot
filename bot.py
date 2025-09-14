import logging
import os
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
import yt_dlp

# Настройка логирования
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)

# Конфигурация
TOKEN = "8466952824:AAEVDBxXfFnoTK525fRKhqlOC7KVduumrJM"  # <-- ЗАМЕНИТЕ ЭТО НА СВОЙ ТОКЕН!
PORT = int(os.environ.get('PORT', 8443)) # Важно для деплоя на Railway/Koyeb

# Обработчики команд
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text('Привет! 👋 Просто отправь мне ссылку на видео (YouTube, VK, Twitter и др.), и я скачаю его!')

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text('Помощь: Отправь мне ссылку на видео. Работает с большинством популярных платформ.')

# Главный обработчик - скачивание видео
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_message = update.message.text
    user_id = update.message.from_user.id
    chat_id = update.message.chat_id

    logger.info(f"User {user_id} sent: {user_message}")

    if not user_message.startswith(('http://', 'https://')):
        await update.message.reply_text("⚠️ Это не похоже на ссылку. Отправь мне действительный URL, например, с YouTube.")
        return

    # Сообщаем пользователю о начале обработки
    status_message = await update.message.reply_text("🔍 *Ищу видео...* Пожалуйста, подожди.", parse_mode='Markdown')

    try:
        # Настройки для yt-dlp
        ydl_opts = {
            'outtmpl': '%(title).100s.%(ext)s',  # Обрезаем длинное название
            'format': 'best[filesize<50M]',      # Выбираем лучший формат, но меньше 50 МБ (лимит Telegram)
            'quiet': True,
            'no_warnings': True,
            'postprocessors': [{
                'key': 'FFmpegVideoConvertor',
                'preferedformat': 'mp4',         # Конвертируем в mp4 для лучшей совместимости
            }],
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(user_message, download=False)
            video_title = info.get('title', 'video')[:50] + "..." # Сокращаем заголовок

            await status_message.edit_text(f"📥 *Скачиваю:* _{video_title}_", parse_mode='Markdown')
            file_path = ydl.prepare_filename(info)
            ydl.download([user_message])

            # Отправляем видео
            await status_message.edit_text("📤 *Отправляю видео...*", parse_mode='Markdown')
            with open(file_path, 'rb') as video_file:
                await context.bot.send_video(
                    chat_id=chat_id,
                    video=video_file,
                    caption=video_title,
                    supports_streaming=True # Для возможности просмотра до загрузки (важно для iPhone!)
                )
            await status_message.delete()

            # Удаляем файл с сервера
            os.remove(file_path)

    except yt_dlp.utils.DownloadError as e:
        error_msg = "❌ Не удалось скачать видео. Убедись, что ссылка правильная и видео доступно."
        logger.error(f"DownloadError for {user_message}: {e}")
        await status_message.edit_text(error_msg)
    except Exception as e:
        error_msg = f"❌ Произошла непредвиденная ошибка: {str(e)}"
        logger.error(f"Unexpected error: {e}")
        await status_message.edit_text(error_msg)

def main():
    # Создаем приложение
    application = Application.builder().token(TOKEN).build()

    # Добавляем обработчики
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    # Запускаем бота (режим polling для локального теста)
    print("Бот запущен! Для остановки нажми Ctrl+C.")
    application.run_polling()

if __name__ == '__main__':
    main()
