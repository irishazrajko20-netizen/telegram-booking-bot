import openpyxl
from pathlib import Path
import os

class ExcelPriceLoader:
    def __init__(self, file_path):
        self.file_path = file_path
        self.services = []
        self.load_services()
    
    def load_services(self):
        """Загружает услуги из Excel-файла"""
        full_path = Path(self.file_path)
        
        # Проверяем существование файла
        if not full_path.exists():
            print(f"❌ ФАЙЛ НЕ НАЙДЕН: {self.file_path}")
            print(f"Текущая папка: {os.getcwd()}")
            print("Создайте файл Excel с колонками: Название услуги | Цена | Длительность (мин)")
            return
        
        try:
            # Загружаем workbook
            workbook = openpyxl.load_workbook(self.file_path, data_only=True)
            sheet = workbook.active
            
            self.services = []
            for row_idx, row in enumerate(sheet.iter_rows(min_row=2, values_only=True), start=2):
                # Пропускаем пустые строки
                if not row[0] or not row[1]:
                    continue
                
                name = str(row[0]).strip()
                
                # Обработка цены
                price = row[1]
                if price is None:
                    continue
                    
                if isinstance(price, str):
                    price = price.replace(' ', '').replace('₽', '').replace(',', '.').replace('от', '')
                    if '/' in price:
                        price = price.split('/')[0]
                    try:
                        price = float(price)
                    except:
                        print(f"⚠️ Ошибка в строке {row_idx}: цена '{row[1]}' не распознана")
                        continue
                else:
                    price = float(price)
                
                # Обработка длительности
                duration = 60
                if len(row) > 2 and row[2]:
                    if isinstance(row[2], (int, float)):
                        duration = int(row[2])
                    elif isinstance(row[2], str):
                        try:
                            duration = int(float(row[2].replace(' ', '')))
                        except:
                            duration = 60
                
                self.services.append({
                    'id': len(self.services) + 1,
                    'name': name,
                    'price': price,
                    'duration': duration
                })
            
            print(f"✅ УСПЕШНО ЗАГРУЖЕНО {len(self.services)} услуг из файла {self.file_path}")
            
        except Exception as e:
            print(f"❌ ОШИБКА при чтении Excel: {e}")
            print("Проверьте, что файл не открыт в Excel и имеет формат .xlsx")
    
    def get_all_services(self):
        return self.services
    
    def get_service_by_id(self, service_id):
        for service in self.services:
            if service['id'] == service_id:
                return service
        return None