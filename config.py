import os
from dotenv import load_dotenv

# Загружаем переменные из файла .env
load_dotenv()

BOT_TOKEN = os.getenv('BOT_TOKEN')
ADMIN_IDS = [int(id.strip()) for id in os.getenv('ADMIN_IDS', '').split(',') if id.strip()]
EXCEL_FILE = os.getenv('EXCEL_FILE', 'prices.xlsx')

# Временные слоты для записи (можно менять)
TIME_SLOTS = [
    '10:00', '11:00', '12:00', '13:00', 
    '14:00', '15:00', '16:00', '17:00', '18:00'
]

# Настройки синхронизации с Арникой (замени на реальные, когда получишь доступ)
ARNICA_API_URL = 'https://api.arnica.ru/v1/appointments'
ARNICA_API_KEY = ''