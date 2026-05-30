import logging
from datetime import datetime, timedelta, date
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ConversationHandler, MessageHandler, filters, ContextTypes
from config import BOT_TOKEN, TIME_SLOTS, ADMIN_IDS
from excel_loader import ExcelPriceLoader
from database import Database

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Состояния для разговора
SELECTING_SERVICE, SELECTING_DATE, SELECTING_TIME, CONFIRM_BOOKING = range(4)

# Инициализация модулей
price_loader = ExcelPriceLoader('prices.xlsx')
db = Database()

# Хранилище временных данных пользователя (в памяти)
user_data_store = {}

# Временные слоты (можно изменить)
TIME_SLOTS = ['10:00', '11:00', '12:00', '13:00', '14:00', '15:00', '16:00', '17:00', '18:00']

# ---------- Команды ----------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db.register_user(user.id, user.username, user.full_name)
    await update.message.reply_text(
        "✨ Добро пожаловать!\n\n"
        "📋 /price — посмотреть прайс-лист\n"
        "📅 /book — записаться на услугу\n"
        "📝 /my_bookings — мои записи\n"
        "❌ /cancel — отменить запись"
    )

async def price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    services = price_loader.get_all_services()
    if not services:
        await update.message.reply_text("❌ Прайс-лист временно недоступен")
        return

    text = "💰 **НАШ ПРАЙС-ЛИСТ**\n\n"
    for s in services[:30]:
        text += f"• {s['name'][:45]} — {s['price']:,.0f} ₽\n"
    if len(services) > 30:
        text += f"\n... и еще {len(services)-30} услуг"

    keyboard = [[InlineKeyboardButton("📅 Записаться", callback_data="book_now")]]
    await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='Markdown')

async def book_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Начало записи (по команде /book или по кнопке)"""
    query = update.callback_query
    if query:
        await query.answer()
        message = query.message
    else:
        message = update.message

    services = price_loader.get_all_services()
    if not services:
        await message.reply_text("❌ Нет доступных услуг")
        return

    keyboard = []
    for s in services[:15]:
        keyboard.append([InlineKeyboardButton(f"{s['name'][:35]} — {s['price']:,.0f} ₽", callback_data=f"serv_{s['id']}")])
    keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")])

    if query:
        await query.edit_message_text("Выберите услугу:", reply_markup=InlineKeyboardMarkup(keyboard))
    else:
        await message.reply_text("Выберите услугу:", reply_markup=InlineKeyboardMarkup(keyboard))
    return SELECTING_SERVICE

async def select_service(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "back_to_start":
        await start(query, context)
        return ConversationHandler.END

    service_id = int(query.data.split('_')[1])
    service = price_loader.get_service_by_id(service_id)
    if not service:
        await query.edit_message_text("❌ Услуга не найдена")
        return ConversationHandler.END

    user_id = query.from_user.id
    if user_id not in user_data_store:
        user_data_store[user_id] = {}
    user_data_store[user_id]['service'] = service

    # Показать выбор даты (следующие 7 дней)
    keyboard = []
    today = date.today()
    for i in range(7):
        booking_date = today + timedelta(days=i)
        day_names = ['ПН', 'ВТ', 'СР', 'ЧТ', 'ПТ', 'СБ', 'ВС']
        day_name = day_names[booking_date.weekday()]
        date_str = booking_date.strftime('%d.%m.%Y')
        keyboard.append([InlineKeyboardButton(f"{date_str} ({day_name})", callback_data=f"date_{booking_date.isoformat()}")])
    keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data="back_to_services")])

    await query.edit_message_text(
        f"✅ Выбрано: {service['name'][:50]}\n💰 {service['price']:,.0f} ₽\n\n📅 Выберите дату:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return SELECTING_DATE

async def select_date(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "back_to_services":
        await book_start(update, context)
        return SELECTING_SERVICE

    booking_date = query.data.split('_')[1]
    user_id = query.from_user.id
    user_data_store[user_id]['date'] = booking_date

    # Показать свободные временные слоты
    keyboard = []
    for slot in TIME_SLOTS:
        keyboard.append([InlineKeyboardButton(f"🕐 {slot}", callback_data=f"time_{slot}")])
    keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data="back_to_date")])

    await query.edit_message_text(
        f"📅 Дата: {booking_date}\n\n⏰ Выберите время:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return SELECTING_TIME

async def select_time(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "back_to_date":
        await select_service(update, context)
        return SELECTING_SERVICE

    booking_time = query.data.split('_')[1]
    user_id = query.from_user.id
    user_data_store[user_id]['time'] = booking_time

    service = user_data_store[user_id]['service']
    booking_date = user_data_store[user_id]['date']

    confirm_text = (
        "📝 **ПОДТВЕРДИТЕ ЗАПИСЬ**\n\n"
        f"Услуга: {service['name'][:50]}\n"
        f"Стоимость: {service['price']:,.0f} ₽\n"
        f"Дата: {booking_date}\n"
        f"Время: {booking_time}\n\n"
        "✅ Всё верно?"
    )
    keyboard = [
        [InlineKeyboardButton("✅ Да, записаться", callback_data="confirm_yes")],
        [InlineKeyboardButton("❌ Нет, отмена", callback_data="confirm_no")]
    ]
    await query.edit_message_text(confirm_text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='Markdown')
    return CONFIRM_BOOKING

async def confirm_booking(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "confirm_no":
        await query.edit_message_text("❌ Запись отменена. /book — для новой записи")
        return ConversationHandler.END

    user_id = query.from_user.id
    user_data_store[user_id]['status'] = 'waiting_phone'

    # Удаляем сообщение с инлайн-клавиатурой
    await query.message.delete()

    # Кнопка для отправки номера телефона
    phone_button = KeyboardButton("📱 Отправить номер телефона", request_contact=True)
    reply_markup = ReplyKeyboardMarkup([[phone_button]], resize_keyboard=True, one_time_keyboard=True)
    await query.message.chat.send_message(
        "📞 **Остался последний шаг!**\n\nПоделитесь вашим номером телефона, чтобы мы могли с вами связаться.",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )
    return ConversationHandler.END

async def handle_contact(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка номера телефона и сохранение записи"""
    contact = update.message.contact
    user_id = update.effective_user.id
    user_name = update.effective_user.first_name

    if user_id not in user_data_store or user_data_store[user_id].get('status') != 'waiting_phone':
        await update.message.reply_text("❌ Сначала выберите услугу через /book")
        return

    phone = contact.phone_number
    data = user_data_store[user_id]
    service = data['service']
    booking_date = data['date']
    booking_time = data['time']

    # Сохраняем запись в базу данных (вы можете добавить сюда сохранение в файл или CRM)
    booking_id = db.save_booking(
        user_id=user_id,
        service_id=service['id'],
        service_name=service['name'],
        price=service['price'],
        booking_date=booking_date,
        booking_time=booking_time
    )

    # Формируем информацию о записи для администратора
    booking_info = (
        f"\n{'='*50}\n"
        f"🆕 **НОВАЯ ЗАПИСЬ**\n"
        f"{'='*50}\n"
        f"👤 Клиент: {user_name} (@{update.effective_user.username or 'нет username'})\n"
        f"📞 Телефон: {phone}\n"
        f"💇 Услуга: {service['name']}\n"
        f"💰 Цена: {service['price']:,.0f} ₽\n"
        f"📅 Дата: {booking_date}\n"
        f"⏰ Время: {booking_time}\n"
        f"🆔 ID записи: {booking_id}\n"
        f"{'='*50}\n"
    )

    logger.info(booking_info)  # Вывод в консоль

    # Отправляем уведомление администратору
    try:
        for admin_id in ADMIN_IDS:
            await context.bot.send_message(admin_id, booking_info, parse_mode='Markdown')
    except Exception as e:
        logger.error(f"Не удалось отправить уведомление админу: {e}")

    # Убираем клавиатуру с номером телефона
    await update.message.reply_text(
        f"✅ **Вы успешно записаны!**\n\n"
        f"💇 Услуга: {service['name']}\n"
        f"📅 Дата: {booking_date}\n"
        f"⏰ Время: {booking_time}\n"
        f"💰 Стоимость: {service['price']:,.0f} ₽\n\n"
        f"Мы свяжемся с вами по номеру {phone} для подтверждения.\n\n"
        f"Спасибо, что выбрали нас! ✨",
        parse_mode='Markdown',
        reply_markup=ReplyKeyboardRemove()
    )
    await update.message.reply_text("Главное меню:\n/price — прайс\n/book — новая запись\n/my_bookings — мои записи")

    # Очищаем временные данные
    del user_data_store[user_id]

async def my_bookings(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показывает записи пользователя"""
    user = update.effective_user
    bookings = db.get_user_bookings(user.id)
    if not bookings:
        await update.message.reply_text("У вас нет активных записей. /book")
        return
    text = "📝 **Ваши записи:**\n\n"
    for b in bookings:
        date_display = datetime.fromisoformat(b['booking_date']).strftime('%d.%m.%Y')
        text += f"🆔 #{b['id']} — {b['service_name'][:30]}\n   {date_display} в {b['booking_time']}\n\n"
    await update.message.reply_text(text[:4000], parse_mode='Markdown')

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отмена текущей записи (сброс состояния)"""
    user_id = update.effective_user.id
    if user_id in user_data_store:
        del user_data_store[user_id]
    await update.message.reply_text("❌ Запись отменена. /book — для новой записи")

# ---------- Запуск бота ----------
def main():
    print("🚀 Запуск бота...")
    application = Application.builder().token(BOT_TOKEN).build()

    # ConversationHandler для процесса записи
    conv_handler = ConversationHandler(
        entry_points=[
            CommandHandler('book', book_start),
            CallbackQueryHandler(book_start, pattern='^book_now$')
        ],
        states={
            SELECTING_SERVICE: [CallbackQueryHandler(select_service, pattern='^serv_|^back_to_services$')],
            SELECTING_DATE: [CallbackQueryHandler(select_date, pattern='^date_|^back_to_services$')],
            SELECTING_TIME: [CallbackQueryHandler(select_time, pattern='^time_|^back_to_date$')],
            CONFIRM_BOOKING: [CallbackQueryHandler(confirm_booking, pattern='^confirm_|^back_to_date$')],
        },
        fallbacks=[CommandHandler('cancel', cancel)],
    )

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("price", price))
    application.add_handler(conv_handler)
    application.add_handler(CommandHandler("my_bookings", my_bookings))
    application.add_handler(CommandHandler("cancel", cancel))
    application.add_handler(MessageHandler(filters.CONTACT, handle_contact))

    print("🤖 Бот запущен. Нажмите Ctrl+C для остановки.")
    application.run_polling()

if __name__ == "__main__":
    main()