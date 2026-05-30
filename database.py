import sqlite3
from datetime import datetime, date

class Database:
    def __init__(self, db_path='bookings.db'):
        self.db_path = db_path
        self.init_db()
    
    def init_db(self):
        """Создает таблицы, если их нет"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Таблица пользователей
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    full_name TEXT,
                    phone TEXT,
                    registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Таблица записей
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS bookings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    service_id INTEGER,
                    service_name TEXT,
                    price REAL,
                    booking_date DATE,
                    booking_time TEXT,
                    status TEXT DEFAULT 'active',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    arnica_synced BOOLEAN DEFAULT 0,
                    FOREIGN KEY (user_id) REFERENCES users (user_id)
                )
            ''')
            conn.commit()
    
    def register_user(self, user_id, username, full_name):
        """Регистрирует пользователя"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT OR REPLACE INTO users (user_id, username, full_name)
                VALUES (?, ?, ?)
            ''', (user_id, username, full_name))
            conn.commit()
    
    def save_booking(self, user_id, service_id, service_name, price, booking_date, booking_time):
        """Сохраняет запись"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO bookings (user_id, service_id, service_name, price, booking_date, booking_time)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (user_id, service_id, service_name, price, booking_date, booking_time))
            conn.commit()
            return cursor.lastrowid
    
    def get_user_bookings(self, user_id, status='active'):
        """Получает записи пользователя"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM bookings 
                WHERE user_id = ? AND status = ?
                ORDER BY booking_date, booking_time
            ''', (user_id, status))
            return [dict(row) for row in cursor.fetchall()]
    
    def cancel_booking(self, booking_id, user_id):
        """Отменяет запись"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE bookings 
                SET status = 'cancelled' 
                WHERE id = ? AND user_id = ?
            ''', (booking_id, user_id))
            conn.commit()
            return cursor.rowcount > 0
    
    def get_booking_by_id(self, booking_id, user_id):
        """Получает запись по ID"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM bookings WHERE id = ? AND user_id = ?
            ''', (booking_id, user_id))
            return dict(cursor.fetchone()) if cursor.fetchone() else None
    
    def is_time_slot_free(self, booking_date, booking_time):
        """Проверяет, свободен ли временной слот"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT COUNT(*) FROM bookings 
                WHERE booking_date = ? AND booking_time = ? AND status = 'active'
            ''', (booking_date, booking_time))
            count = cursor.fetchone()[0]
            return count == 0