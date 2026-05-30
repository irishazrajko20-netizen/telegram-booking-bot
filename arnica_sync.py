import requests
import json
from datetime import datetime
from config import ARNICA_API_URL, ARNICA_API_KEY

class ArnicaSync:
    """Класс для синхронизации с CRM Арника"""
    
    @staticmethod
    def create_appointment(booking_data):
        """
        Создает запись в Арнике.
        Здесь нужна реальная документация API Арники.
        Этот код — шаблон, который нужно адаптировать.
        """
        if not ARNICA_API_URL or not ARNICA_API_KEY:
            print("Арника не настроена. Запись сохранена локально.")
            return True  # Имитируем успех
        
        # Пример структуры запроса (нужно уточнить в документации Арники)
        payload = {
            'client_name': booking_data.get('client_name'),
            'client_phone': booking_data.get('client_phone'),
            'service': booking_data.get('service_name'),
            'date': booking_data.get('booking_date'),
            'time': booking_data.get('booking_time'),
            'duration': booking_data.get('duration', 60),
            'source': 'telegram_bot'
        }
        
        headers = {
            'Authorization': f'Bearer {ARNICA_API_KEY}',
            'Content-Type': 'application/json'
        }
        
        try:
            # Это пример — замени на реальный эндпоинт Арники
            # response = requests.post(f"{ARNICA_API_URL}/appointments", 
            #                         json=payload, headers=headers)
            # return response.status_code == 201
            
            # Пока имитируем успешную синхронизацию
            print(f"[СИНХРОНИЗАЦИЯ] Создана запись в Арнике: {payload}")
            return True
            
        except Exception as e:
            print(f"Ошибка синхронизации с Арникой: {e}")
            return False
    
    @staticmethod
    def cancel_appointment(arnica_appointment_id):
        """Отменяет запись в Арнике по её ID"""
        if not ARNICA_API_URL or not ARNICA_API_KEY:
            return True
        
        try:
            # response = requests.delete(f"{ARNICA_API_URL}/appointments/{arnica_appointment_id}",
            #                           headers={'Authorization': f'Bearer {ARNICA_API_KEY}'})
            # return response.status_code == 200
            print(f"[СИНХРОНИЗАЦИЯ] Отменена запись {arnica_appointment_id} в Арнике")
            return True
        except Exception as e:
            print(f"Ошибка отмены в Арнике: {e}")
            return False