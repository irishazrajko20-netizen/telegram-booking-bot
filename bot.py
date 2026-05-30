import logging
import asyncio
from datetime import datetime, timedelta, date
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, 
    ConversationHandler, ContextTypes
)

from config import BOT_TOKEN, TIME_SLOTS, ADMIN_IDS
from excel_loader import ExcelPriceLoader
from database import Database
from arnica_sync import ArnicaSync

# Настройка логирования
logging.basicConfig(level=logging.INFO)

# Состояния для ConversationHandler
SELECTING_SERVICE, SELECTING_DATE, SELECTING_TIME, CONFIRM_BOOKING = range(4)

# Инициализация
price_loader = ExcelPriceLoader('prices.xlsx')
db = Database()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db.register_user(user.id, user.username, user.full_name)
    
    await update.message.reply_text(
        f"✨ Добро пожаловать, {user.first_name}!\n\n"
        "Я бот для записи на услуги.\n\n"
        "📋 /price — посмотреть прайс-лист\n"
        "📅 /book — записаться на услугу\n"
        "📝 /my_bookings — мои записи\n"
        "❌ /cancel — отменить запись"
    )

async def price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показывает прайс-лист из Excel"""
    services = price_loader.get_all_services()
    
    if not services:
        await update.message.reply_text("❌ Прайс-лист временно недоступен")
        return
    
    price_text = "💰 **Наш прайс-лист**\n\n"
    for service in services[:30]:
        price_text += f"• {service['name'][:50]} — {service['price']:,.0f} ₽\n"
    
    if len(services) > 30:
        price_text += f"\n... и еще {len(services) - 30} услуг. Для записи используйте /book"
    
    keyboard = [[InlineKeyboardButton("📅 Записаться", callback_data="book")]]
    await update.message.reply_text(price_text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='Markdown')

async def book_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    services = price_loader.get_all_services()
    
    if not services:
        await update.message.reply_text("❌ Нет доступных услуг")
        return ConversationHandler.END
    
    keyboard = []
    for service in services[:20]:
        keyboard.append([InlineKeyboardButton(
            f"{service['name'][:40]} — {service['price']:,.0f} ₽", 
            callback_data=f"service_{service['id']}"
        )])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("Выберите услугу:", reply_markup=reply_markup)
    return SELECTING_SERVICE

async def select_service(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    service_id = int(query.data.split('_')[1])
    service = price_loader.get_service_by_id(service_id)
    
    if not service:
        await query.edit_message_text("❌ Услуга не найдена")
        return ConversationHandler.END
    
    context.user_data['booking'] = {
        'service_id': service['id'],
        'service_name': service['name'],
        'price': service['price'],
        'duration': service['duration']
    }
    
    keyboard = []
    today = date.today()
    
    for i in range(7):
        booking_date = today + timedelta(days=i)
        day_name = ['ПН', 'ВТ', 'СР', 'ЧТ', 'ПТ', 'СБ', 'ВС'][booking_date.weekday()]
        date_str = booking_date.strftime('%d.%m.%Y')
        keyboard.append([InlineKeyboardButton(
            f"{date_str} ({day_name})", 
            callback_data=f"date_{booking_date.isoformat()}"
        )])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(
        f"✅ Выбрано: {service['name'][:50]}\n💰 {service['price']:,.0f} ₽\n\n📅 Выберите дату:",
        reply_markup=reply_markup
    )
    return SELECTING_DATE

async def select_date(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    booking_date = query.data.split('_')[1]
    context.user_data['booking']['date'] = booking_date
    
    keyboard = []
    for time_slot in TIME_SLOTS:
        if db.is_time_slot_free(booking_date, time_slot):
            keyboard.append([InlineKeyboardButton(f"🕐 {time_slot}", callback_data=f"time_{time_slot}")])
    
    if not keyboard:
        await query.edit_message_text("Нет свободных слотов. Выберите другую дату:")
        return SELECTING_DATE
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text("⏰ Выберите время:", reply_markup=reply_markup)
    return SELECTING_TIME

async def select_time(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    booking_time = query.data.split('_')[1]
    booking_date = context.user_data['booking']['date']
    
    if not db.is_time_slot_free(booking_date, booking_time):
        await query.edit_message_text("Это время уже занято. Выберите другое:")
        return SELECTING_TIME
    
    context.user_data['booking']['time'] = booking_time
    booking = context.user_data['booking']
    
    confirm_text = (
        "📝 **Подтвердите запись**\n\n"
        f"Услуга: {booking['service_name'][:50]}\n"
        f"Стоимость: {booking['price']:,.0f} ₽\n"
        f"Дата: {booking['date']}\n"
        f"Время: {booking_time}\n\n"
        "✅ Всё верно?"
    )
    
    keyboard = [
        [InlineKeyboardButton("✅ Да", callback_data="confirm_yes")],
        [InlineKeyboardButton("❌ Нет", callback_data="confirm_no")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(confirm_text, reply_markup=reply_markup, parse_mode='Markdown')
    return CONFIRM_BOOKING

async def confirm_booking(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.data == "confirm_no":
        await query.edit_message_text("❌ Запись отменена.")
        return ConversationHandler.END
    
    booking = context.user_data['booking']
    user = update.effective_user
    
    booking_id = db.save_booking(
        user_id=user.id,
        service_id=booking['service_id'],
        service_name=booking['service_name'],
        price=booking['price'],
        booking_date=booking['date'],
        booking_time=booking['time']
    )
    
    await query.edit_message_text(
        f"✅ Запись #{booking_id} подтверждена!\n\n"
        f"Услуга: {booking['service_name'][:50]}\n"
        f"Дата: {booking['date']} в {booking['time']}\n\n"
        f"Посмотреть записи: /my_bookings",
        parse_mode='Markdown'
    )
    context.user_data.clear()
    return ConversationHandler.END

async def my_bookings(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    bookings = db.get_user_bookings(user.id)
    
    if not bookings:
        await update.message.reply_text("У вас нет активных записей. /book")
        return
    
    text = "📝 **Ваши записи:**\n\n"
    for booking in bookings:
        date_display = datetime.fromisoformat(booking['booking_date']).strftime('%d.%m.%Y')
        text += f"#{booking['id']} — {booking['service_name'][:30]}\n   {date_display} в {booking['booking_time']}\n\n"
    
    await update.message.reply_text(text[:4000], parse_mode='Markdown')

async def cancel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    bookings = db.get_user_bookings(user.id)
    
    if not bookings:
        await update.message.reply_text("У вас нет активных записей.")
        return
    
    keyboard = []
    for booking in bookings:
        date_display = datetime.fromisoformat(booking['booking_date']).strftime('%d.%m')
        keyboard.append([InlineKeyboardButton(
            f"#{booking['id']} — {booking['service_name'][:30]} ({date_display} {booking['booking_time']})",
            callback_data=f"cancel_{booking['id']}"
        )])
    
    await update.message.reply_text("Выберите запись для отмены:", reply_markup=InlineKeyboardMarkup(keyboard))

async def cancel_booking(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    booking_id = int(query.data.split('_')[1])
    user = update.effective_user
    
    booking = db.get_booking_by_id(booking_id, user.id)
    
    if not booking:
        await query.edit_message_text("❌ Запись не найдена.")
        return
    
    if db.cancel_booking(booking_id, user.id):
        await query.edit_message_text(f"✅ Запись #{booking_id} отменена.")
    else:
        await query.edit_message_text("❌ Не удалось отменить запись.")

def main():
    print("Запуск бота...")
    application = Application.builder().token(BOT_TOKEN).build()
    
    booking_handler = ConversationHandler(
        entry_points=[CommandHandler('book', book_start)],
        states={
            SELECTING_SERVICE: [CallbackQueryHandler(select_service, pattern='^service_')],
            SELECTING_DATE: [CallbackQueryHandler(select_date, pattern='^date_')],
            SELECTING_TIME: [CallbackQueryHandler(select_time, pattern='^time_')],
            CONFIRM_BOOKING: [CallbackQueryHandler(confirm_booking, pattern='^(confirm_yes|confirm_no)')],
        },
        fallbacks=[CommandHandler('cancel', start)],
    )
    
    application.add_handler(CommandHandler('start', start))
    application.add_handler(CommandHandler('price', price))
    application.add_handler(booking_handler)
    application.add_handler(CommandHandler('my_bookings', my_bookings))
    application.add_handler(CommandHandler('cancel', cancel_command))
    application.add_handler(CallbackQueryHandler(cancel_booking, pattern='^cancel_'))
    
    print("🤖 Бот запущен.")
    application.run_polling()

if __name__ == '__main__':
    main()