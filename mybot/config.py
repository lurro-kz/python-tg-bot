import os
from dotenv import load_dotenv

load_dotenv()  # загружаем переменные из .env

TOKEN = os.getenv("BOT_TOKEN")
if not TOKEN:
    raise ValueError("❌ Не найден BOT_TOKEN в .env файле!")

DEFAULT_FEE = 0.0  # комиссия по умолчанию в %
DB_NAME = 'arbitrage_bot.db'

# === ГЛОБАЛЬНЫЕ ПЕРЕМЕННЫЕ ДЛЯ КУРСОВ ===
buy_rate = None
sell_rate = None