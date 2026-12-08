import sys
import os
from datetime import date

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "db"))

from database import Database
from login_window import LoginWindow

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QScrollArea, QPushButton, QMessageBox, QLineEdit, QComboBox,
    QTableWidget, QTableWidgetItem, QHeaderView, QStackedWidget,
    QGridLayout, QFrame, QAbstractItemView, QDialog, QSpinBox, QFormLayout
)
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtCore import Qt

from styles import MAIN_STYLE
from utils import get_resource_path, CustomSpinBox
from product_card import ProductCard
from catalog import create_card
from admin_panel import AdminPanelDialog


# ==============================================================================
# ДИАЛОГ ДОБАВЛЕНИЯ ЗАКАЗА (ИСПРАВЛЕННЫЙ)
# ==============================================================================
class AddOrderDialog(QDialog):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.cart_items = []
        self.selected_product_id = None
        self.selected_price = 0.0

        self.setWindowTitle("Добавить заказ")
        self.resize(500, 700)
        self.setStyleSheet("""
            QDialog { background-color: #F8F9FA; }
            QLabel { color: #333333; font-weight: bold; font-size: 13px; }
            QComboBox, QLineEdit { border: 1px solid #CCCCCC; border-radius: 5px; padding: 5px; background-color: #FFFFFF; color: #000000; font-size: 14px; }
            QPushButton { border-radius: 5px; padding: 8px; font-weight: bold; font-size: 14px; }
            QPushButton#btnPrimary { background-color: #70B2AF; color: white; }
            QPushButton#btnPrimary:hover { background-color: #5c9694; }
            QPushButton#btnSuccess { background-color: #28a745; color: white; }
            QPushButton#btnSuccess:hover { background-color: #218838; }
            QPushButton#btnCancel { background-color: #E0E0E0; color: #333333; }
            QPushButton#btnCancel:hover { background-color: #CCCCCC; }
        """)
        self.setup_ui()
        self.load_products()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        # Клиент
        layout.addWidget(QLabel("Клиент:"))
        self.client_combo = QComboBox()
        conn = self.db.get_connection()
        if conn:
            try:
                with conn.cursor() as cursor:
                    cursor.execute("SELECT user_id, CONCAT_WS(' ', last_name, first_name) FROM users WHERE role_id = 3")
                    for user in cursor.fetchall():
                        self.client_combo.addItem(user[1], user[0])
            except Exception as e:
                QMessageBox.warning(self, "Ошибка SQL", f"Не удалось загрузить клиентов:\n{e}")
            finally:
                self.db.release_connection(conn)
        layout.addWidget(self.client_combo)

        # Статус
        layout.addWidget(QLabel("Статус:"))
        self.status_combo = QComboBox()
        self.status_combo.addItems(["Новый", "В обработке", "Завершён"])
        self.status_combo.setCurrentIndex(0)
        layout.addWidget(self.status_combo)

        # Поиск товара
        layout.addWidget(QLabel("Поиск товара:"))
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Введите название...")
        self.search_input.textChanged.connect(self.load_products)
        layout.addWidget(self.search_input)

        # Таблица товаров
        layout.addWidget(QLabel("Товар:"))
        self.products_table = QTableWidget()
        self.products_table.setColumnCount(2)
        self.products_table.setHorizontalHeaderLabels(["Наименование", "Цена"])
        self.products_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.products_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.products_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.products_table.verticalHeader().setVisible(False)
        self.products_table.setMaximumHeight(150)
        self.products_table.cellClicked.connect(self.on_product_selected)
        layout.addWidget(self.products_table)

        # РАЗМЕР
        layout.addWidget(QLabel("Размер (Вариант):"))
        self.size_combo = QComboBox()
        self.size_combo.currentIndexChanged.connect(self.on_size_selected)
        layout.addWidget(self.size_combo)

        # Количество
        layout.addWidget(QLabel("Количество:"))
        self.quantity_spin = CustomSpinBox()
        self.quantity_spin.setMinimum(1)
        self.quantity_spin.setMaximum(1)
        self.quantity_spin.setStyleSheet("""
            QSpinBox { 
                border: 1px solid #CCCCCC; border-radius: 5px; padding: 4px 8px; 
                padding-right: 28px; background-color: #FFFFFF; color: #000000; 
                font-size: 14px; 
            } 
            QSpinBox:focus { border: 1px solid #70B2AF; }
        """)
        layout.addWidget(self.quantity_spin)

        # Кнопка добавить в заказ (временная)
        self.add_item_btn = QPushButton("Добавить в заказ")
        self.add_item_btn.setObjectName("btnPrimary")
        self.add_item_btn.clicked.connect(self.add_item_to_temp)
        layout.addWidget(self.add_item_btn)

        # Счетчик добавленного
        self.counter_label = QLabel("Добавлено позиций: 0")
        self.counter_label.setStyleSheet("color: #555; font-size: 12px;")
        layout.addWidget(self.counter_label)

        layout.addStretch()

        # Кнопки сохранения / отмены
        self.save_order_btn = QPushButton("Сохранить заказ")
        self.save_order_btn.setObjectName("btnSuccess")
        self.save_order_btn.clicked.connect(self.save_order)
        layout.addWidget(self.save_order_btn)

        self.cancel_button = QPushButton("Отмена")
        self.cancel_button.setObjectName("btnCancel")
        self.cancel_button.clicked.connect(self.reject)
        layout.addWidget(self.cancel_button)

    def load_products(self):
        search = self.search_input.text().strip()
        conn = self.db.get_connection()
        if not conn: return
        try:
            with conn.cursor() as cursor:
                cursor.execute("""
                    SELECT p.product_id, p.name, p.price
                    FROM products p
                    WHERE p.name ILIKE %s
                    ORDER BY p.name
                """, (f"%{search}%",))
                products = cursor.fetchall()
                
                self.products_table.setRowCount(len(products))
                for row, prod in enumerate(products):
                    p_id, name, price = prod
                    
                    name_item = QTableWidgetItem(str(name))
                    name_item.setData(Qt.UserRole, p_id)
                    name_item.setData(Qt.UserRole + 1, float(price))
                    
                    self.products_table.setItem(row, 0, name_item)
                    self.products_table.setItem(row, 1, QTableWidgetItem(f"{price:.2f} ₽"))
        except Exception as e:
            print(f"Ошибка поиска: {e}")
        finally:
            self.db.release_connection(conn)

    def on_product_selected(self, row, column):
        item = self.products_table.item(row, 0)
        if not item: return
        
        self.selected_product_id = item.data(Qt.UserRole)
        self.selected_price = item.data(Qt.UserRole + 1)

        # Загружаем размеры для товара (ТОЛЬКО ТЕ, ЧТО ЕСТЬ В НАЛИЧИИ)
        self.size_combo.blockSignals(True) 
        self.size_combo.clear()
        
        conn = self.db.get_connection()
        if conn:
            try:
                with conn.cursor() as cursor:
                    cursor.execute("""
                        SELECT s.size_id, s.value, si.quantity
                        FROM stock_items si
                        JOIN sizes s ON si.size_id = s.size_id
                        WHERE si.product_id = %s AND si.quantity > 0
                    """, (self.selected_product_id,))
                    sizes = cursor.fetchall()
                    
                    if not sizes:
                        # Если остатков нет, показываем сообщение
                        self.size_combo.addItem("Нет в наличии", None)
                    else:
                        for size in sizes:
                            self.size_combo.addItem(f"{size[1]} (В наличии: {size[2]})", size[0])
            except Exception as e:
                QMessageBox.warning(self, "Ошибка SQL", f"Не удалось загрузить размеры:\n{e}")
            finally:
                self.db.release_connection(conn)
        
        self.size_combo.blockSignals(False)
        self.on_size_selected()

    def on_size_selected(self):
        size_id = self.size_combo.currentData()
        if not size_id or not self.selected_product_id:
            self.quantity_spin.setMaximum(1)
            return
            
        conn = self.db.get_connection()
        if conn:
            try:
                with conn.cursor() as cursor:
                    cursor.execute("""
                        SELECT COALESCE(SUM(quantity), 0) 
                        FROM stock_items 
                        WHERE product_id = %s AND size_id = %s
                    """, (self.selected_product_id, size_id))
                    stock = cursor.fetchone()[0]
                    self.quantity_spin.setMaximum(stock if stock > 0 else 1)
            except Exception as e:
                print(f"Ошибка остатков размера: {e}")
            finally:
                self.db.release_connection(conn)

    def add_item_to_temp(self):
        if not self.selected_product_id:
            QMessageBox.warning(self, "Ошибка", "Выберите товар из таблицы!")
            return
            
        size_id = self.size_combo.currentData()
        if not size_id:
            QMessageBox.warning(self, "Ошибка", "Выберите размер (или товара нет в наличии)!")
            return

        qty = self.quantity_spin.value()
        name = self.products_table.currentItem().text()
        
        self.cart_items.append({
            'product_id': self.selected_product_id,
            'size_id': size_id,
            'quantity': qty,
            'price': self.selected_price,
            'name': name
        })
        
        self.counter_label.setText(f"Добавлено позиций: {len(self.cart_items)}")
        QMessageBox.information(self, "Успех", "Товар добавлен в список. Не забудьте нажать 'Сохранить заказ'.")

    def save_order(self):
        if not self.cart_items:
            QMessageBox.warning(self, "Ошибка", "Вы не добавили ни одного товара в заказ!")
            return

        user_id = self.client_combo.currentData()
        if not user_id:
            QMessageBox.warning(self, "Ошибка", "Выберите клиента!")
            return
            
        status = self.status_combo.currentText()
        conn = self.db.get_connection()
        if not conn: return

        try:
            with conn.cursor() as cursor:
                # ВСТАВЛЯЕМ СТАТУС В БД
                cursor.execute(
                    "INSERT INTO orders (order_date, user_id, status) VALUES (%s, %s, %s) RETURNING order_id",
                    (date.today(), user_id, status)
                )
                order_id = cursor.fetchone()[0]

                for item in self.cart_items:
                    cursor.execute(
                        "INSERT INTO order_items (order_id, product_id, size_id, quantity, price) VALUES (%s, %s, %s, %s, %s)",
                        (order_id, item['product_id'], item['size_id'], item['quantity'], item['price'])
                    )
                    
                    # ТОЧЕЧНОЕ СПИСАНИЕ ПО РАЗМЕРУ (ИСПРАВЛЕНО)
                    cursor.execute("""
                        UPDATE stock_items 
                        SET quantity = quantity - %s 
                        WHERE product_id = %s AND size_id = %s
                    """, (item['quantity'], item['product_id'], item['size_id']))

            conn.commit()
            QMessageBox.information(self, "Успех", f"Заказ №{order_id} успешно создан со статусом '{status}'!")
            self.accept()
        except Exception as e:
            conn.rollback()
            QMessageBox.critical(self, "Ошибка", f"Ошибка при сохранении заказа:\n{e}")
        finally:
            self.db.release_connection(conn)


# ==============================================================================
# ДИАЛОГ РЕДАКТИРОВАНИЯ ЗАКАЗА (НОВЫЙ)
# ==============================================================================
class EditOrderDialog(QDialog):
    def __init__(self, db, order_id, parent=None):
        super().__init__(parent)
        self.db = db
        self.order_id = order_id
        self.cart_items = []
        self.selected_product_id = None
        self.selected_price = 0.0
        self.original_items = [] # Для возврата остатков при отмене

        self.setWindowTitle(f"Редактирование заказа №{order_id}")
        self.resize(650, 800)
        self.setStyleSheet("""
            QDialog { background-color: #F8F9FA; }
            QLabel { color: #333333; font-weight: bold; font-size: 13px; }
            QComboBox, QLineEdit { border: 1px solid #CCCCCC; border-radius: 5px; padding: 5px; background-color: #FFFFFF; color: #000000; font-size: 14px; }
            QPushButton { border-radius: 5px; padding: 8px; font-weight: bold; font-size: 14px; }
            QPushButton#btnPrimary { background-color: #70B2AF; color: white; }
            QPushButton#btnPrimary:hover { background-color: #5c9694; }
            QPushButton#btnSuccess { background-color: #28a745; color: white; }
            QPushButton#btnSuccess:hover { background-color: #218838; }
            QPushButton#btnCancel { background-color: #E0E0E0; color: #333333; }
            QPushButton#btnCancel:hover { background-color: #CCCCCC; }
            QPushButton#btnDanger { background-color: #ff4d4d; color: white; }
            QPushButton#btnDanger:hover { background-color: #cc0000; }
        """)
        self.setup_ui()
        self.load_order_data()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        # Статус
        layout.addWidget(QLabel("Статус заказа:"))
        self.status_combo = QComboBox()
        self.status_combo.addItems(["Новый", "В обработке", "Завершён", "Отменён"])
        layout.addWidget(self.status_combo)

        # Таблица текущих позиций заказа
        layout.addWidget(QLabel("Состав заказа (можно изменять):"))
        self.items_table = QTableWidget()
        self.items_table.setColumnCount(4)
        self.items_table.setHorizontalHeaderLabels(["Товар", "Размер", "Кол-во", "Цена"])
        self.items_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.items_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.items_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.items_table.verticalHeader().setVisible(False)
        self.items_table.setMaximumHeight(200)
        layout.addWidget(self.items_table)

        # Кнопки управления позициями
        btn_layout = QHBoxLayout()
        self.remove_item_btn = QPushButton("Удалить выбранную позицию")
        self.remove_item_btn.setObjectName("btnDanger")
        self.remove_item_btn.clicked.connect(self.remove_selected_item)
        btn_layout.addWidget(self.remove_item_btn)
        
        self.refresh_item_btn = QPushButton("Обновить список")
        self.refresh_item_btn.setObjectName("btnPrimary")
        self.refresh_item_btn.clicked.connect(self.refresh_items_table)
        btn_layout.addWidget(self.refresh_item_btn)
        layout.addLayout(btn_layout)

        # Разделитель
        layout.addWidget(QLabel("--- Добавить новый товар в заказ ---"))

        # Поиск товара
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Поиск товара для добавления...")
        self.search_input.textChanged.connect(self.load_available_products)
        layout.addWidget(self.search_input)

        # Таблица доступных товаров
        self.products_table = QTableWidget()
        self.products_table.setColumnCount(2)
        self.products_table.setHorizontalHeaderLabels(["Товар", "Цена"])
        self.products_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.products_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.products_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.products_table.verticalHeader().setVisible(False)
        self.products_table.setMaximumHeight(120)
        self.products_table.cellClicked.connect(self.on_product_selected)
        layout.addWidget(self.products_table)

        # Размер и количество для нового товара
        form_layout = QHBoxLayout()
        form_layout.addWidget(QLabel("Размер:"))
        self.size_combo = QComboBox()
        self.size_combo.currentIndexChanged.connect(self.on_size_selected)
        form_layout.addWidget(self.size_combo, 1)
        
        form_layout.addWidget(QLabel("Кол-во:"))
        self.quantity_spin = CustomSpinBox()
        self.quantity_spin.setMinimum(1)
        self.quantity_spin.setMaximum(1)
        form_layout.addWidget(self.quantity_spin)
        layout.addLayout(form_layout)

        self.add_item_btn = QPushButton("Добавить в заказ")
        self.add_item_btn.setObjectName("btnPrimary")
        self.add_item_btn.clicked.connect(self.add_item_to_temp)
        layout.addWidget(self.add_item_btn)

        layout.addStretch()

        # Кнопки сохранения / отмены
        self.save_btn = QPushButton("Сохранить изменения")
        self.save_btn.setObjectName("btnSuccess")
        self.save_btn.clicked.connect(self.save_changes)
        layout.addWidget(self.save_btn)

        self.cancel_btn = QPushButton("Отмена")
        self.cancel_btn.setObjectName("btnCancel")
        self.cancel_btn.clicked.connect(self.reject)
        layout.addWidget(self.cancel_btn)

    def load_order_data(self):
        conn = self.db.get_connection()
        if not conn: return
        try:
            with conn.cursor() as cursor:
                # Загружаем статус
                cursor.execute("SELECT status FROM orders WHERE order_id = %s", (self.order_id,))
                res = cursor.fetchone()
                if res:
                    status = res[0] if res[0] else "Новый"
                    idx = self.status_combo.findText(status)
                    if idx >= 0:
                        self.status_combo.setCurrentIndex(idx)

                # Загружаем позиции
                cursor.execute("""
                    SELECT oi.product_id, p.name, oi.size_id, s.value, oi.quantity, oi.price
                    FROM order_items oi
                    JOIN products p ON oi.product_id = p.product_id
                    JOIN sizes s ON oi.size_id = s.size_id
                    WHERE oi.order_id = %s
                """, (self.order_id,))
                rows = cursor.fetchall()
                self.original_items = rows # Сохраняем для возможного отката
                self.cart_items = []
                for row in rows:
                    self.cart_items.append({
                        'product_id': row[0],
                        'name': row[1],
                        'size_id': row[2],
                        'size_name': row[3],
                        'quantity': row[4],
                        'price': float(row[5])
                    })
            self.refresh_items_table()
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось загрузить заказ: {e}")
        finally:
            self.db.release_connection(conn)

    def refresh_items_table(self):
        self.items_table.setRowCount(len(self.cart_items))
        for i, item in enumerate(self.cart_items):
            self.items_table.setItem(i, 0, QTableWidgetItem(item['name']))
            self.items_table.setItem(i, 1, QTableWidgetItem(str(item['size_name'])))
            self.items_table.setItem(i, 2, QTableWidgetItem(str(item['quantity'])))
            self.items_table.setItem(i, 3, QTableWidgetItem(f"{item['price']:.2f} ₽"))

    def load_available_products(self):
        search = self.search_input.text().strip()
        conn = self.db.get_connection()
        if not conn: return
        try:
            with conn.cursor() as cursor:
                cursor.execute("""
                    SELECT p.product_id, p.name, p.price
                    FROM products p
                    WHERE p.name ILIKE %s
                    ORDER BY p.name
                """, (f"%{search}%",))
                products = cursor.fetchall()
                self.products_table.setRowCount(len(products))
                for row, prod in enumerate(products):
                    p_id, name, price = prod
                    name_item = QTableWidgetItem(str(name))
                    name_item.setData(Qt.UserRole, p_id)
                    name_item.setData(Qt.UserRole + 1, float(price))
                    self.products_table.setItem(row, 0, name_item)
                    self.products_table.setItem(row, 1, QTableWidgetItem(f"{price:.2f} ₽"))
        except Exception as e:
            print(f"Ошибка поиска: {e}")
        finally:
            self.db.release_connection(conn)

    def on_product_selected(self, row, column):
        item = self.products_table.item(row, 0)
        if not item: return
        self.selected_product_id = item.data(Qt.UserRole)
        self.selected_price = item.data(Qt.UserRole + 1)

        self.size_combo.blockSignals(True)
        self.size_combo.clear()
        conn = self.db.get_connection()
        if conn:
            try:
                with conn.cursor() as cursor:
                    cursor.execute("""
                        SELECT s.size_id, s.value, si.quantity
                        FROM stock_items si
                        JOIN sizes s ON si.size_id = s.size_id
                        WHERE si.product_id = %s AND si.quantity > 0
                    """, (self.selected_product_id,))
                    sizes = cursor.fetchall()
                    if not sizes:
                        self.size_combo.addItem("Нет в наличии", None)
                    else:
                        for size in sizes:
                            self.size_combo.addItem(f"{size[1]} (В наличии: {size[2]})", size[0])
            except Exception as e:
                QMessageBox.warning(self, "Ошибка SQL", f"Не удалось загрузить размеры:\n{e}")
            finally:
                self.db.release_connection(conn)
        self.size_combo.blockSignals(False)
        self.on_size_selected()

    def on_size_selected(self):
        size_id = self.size_combo.currentData()
        if not size_id or not self.selected_product_id:
            self.quantity_spin.setMaximum(1)
            return
        conn = self.db.get_connection()
        if conn:
            try:
                with conn.cursor() as cursor:
                    cursor.execute("SELECT COALESCE(SUM(quantity), 0) FROM stock_items WHERE product_id = %s AND size_id = %s", (self.selected_product_id, size_id))
                    stock = cursor.fetchone()[0]
                    self.quantity_spin.setMaximum(stock if stock > 0 else 1)
            except Exception as e:
                print(f"Ошибка остатков: {e}")
            finally:
                self.db.release_connection(conn)

    def add_item_to_temp(self):
        if not self.selected_product_id:
            QMessageBox.warning(self, "Ошибка", "Выберите товар!")
            return
        size_id = self.size_combo.currentData()
        if not size_id:
            QMessageBox.warning(self, "Ошибка", "Выберите размер!")
            return
        qty = self.quantity_spin.value()
        name = self.products_table.currentItem().text()
        size_name = self.size_combo.currentText().split(" (")[0]

        self.cart_items.append({
            'product_id': self.selected_product_id,
            'name': name,
            'size_id': size_id,
            'size_name': size_name,
            'quantity': qty,
            'price': self.selected_price
        })
        self.refresh_items_table()
        QMessageBox.information(self, "Успех", "Позиция добавлена в список. Нажмите 'Сохранить изменения'.")

    def remove_selected_item(self):
        row = self.items_table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Ошибка", "Выберите позицию для удаления!")
            return
        del self.cart_items[row]
        self.refresh_items_table()

    def save_changes(self):
        if not self.cart_items:
            QMessageBox.warning(self, "Ошибка", "Заказ не может быть пустым! Добавьте товары или удалите заказ.")
            return

        conn = self.db.get_connection()
        if not conn: return
        try:
            with conn.cursor() as cursor:
                # 1. Возвращаем все старые остатки на склад
                for old in self.original_items:
                    cursor.execute("""
                        UPDATE stock_items SET quantity = quantity + %s
                        WHERE product_id = %s AND size_id = %s
                    """, (old[4], old[0], old[2]))

                # 2. Удаляем старые позиции заказа
                cursor.execute("DELETE FROM order_items WHERE order_id = %s", (self.order_id,))

                # 3. Вставляем новые позиции и списываем новые остатки
                for item in self.cart_items:
                    cursor.execute("""
                        INSERT INTO order_items (order_id, product_id, size_id, quantity, price)
                        VALUES (%s, %s, %s, %s, %s)
                    """, (self.order_id, item['product_id'], item['size_id'], item['quantity'], item['price']))

                    cursor.execute("""
                        UPDATE stock_items SET quantity = quantity - %s
                        WHERE product_id = %s AND size_id = %s
                    """, (item['quantity'], item['product_id'], item['size_id']))

                # 4. Обновляем статус заказа
                cursor.execute("UPDATE orders SET status = %s WHERE order_id = %s",
                               (self.status_combo.currentText(), self.order_id))

            conn.commit()
            QMessageBox.information(self, "Успех", "Заказ успешно обновлен!")
            self.accept()
        except Exception as e:
            conn.rollback()
            QMessageBox.critical(self, "Ошибка", f"Ошибка при сохранении изменений:\n{e}")
        finally:
            self.db.release_connection(conn)


# ==============================================================================
# ГЛАВНОЕ ОКНО
# ==============================================================================
class MainWindow(QMainWindow):
    def __init__(self, user_id=None, role_id=None, full_name=None):
        super().__init__()
        self.user_id = user_id
        self.role_id = role_id
        self.full_name = full_name
        self.db = Database()
        role_names = {1: "Администратор", 2: "Менеджер", 3: "Клиент", None: "Гость"}
        self.role_title = role_names.get(self.role_id, "Гость")
        
        self.setWindowTitle("Мир интерьера — Каталог")
        self.resize(1000, 800)
        icon_path = get_resource_path("Мир интерьера.ico")
        self.setWindowIcon(QIcon(icon_path))
        self.setStyleSheet(MAIN_STYLE)
        
        self.selected_order_id = None
        
        self.setup_ui()
        self.setup_role_interface()

    def open_product_card(self, product_data):
        card = ProductCard(product_data, self)
        card.exec()
        self.load_products()

    def switch_page(self, index):
        self.stacked_widget.setCurrentIndex(index)
        titles = {0: "Мир интерьера — Каталог", 1: "Мир интерьера — Корзина", 2: "Мир интерьера — Заказы"}
        self.setWindowTitle(titles.get(index, "Мир интерьера"))
        if index == 0: self.refresh_catalog()
        elif index == 2: self.load_orders()

    def refresh_catalog(self):
        if hasattr(self, "load_products"): self.load_products()

    def go_back(self):
        current_index = self.stacked_widget.currentIndex()
        if current_index > 0: self.switch_page(current_index - 1)

    def setup_ui(self):
        central = QWidget()
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(15, 15, 15, 15)

        # ШАПКА
        header_widget = QWidget()
        header_layout = QHBoxLayout(header_widget)
        header_layout.setContentsMargins(0, 0, 0, 0)
        
        logo_container = QWidget()
        logo_container.setStyleSheet("background-color: #D2F6E7; border-radius: 5px;")
        logo_layout = QHBoxLayout(logo_container)
        logo_layout.setContentsMargins(5, 5, 10, 5)
        logo = QLabel()
        logo_path = get_resource_path("Мир интерьера.png")
        if os.path.exists(logo_path):
            logo.setPixmap(QPixmap(logo_path).scaled(30, 30, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        logo_layout.addWidget(logo)
        logo_text = QLabel("Мир интерьера")
        logo_text.setStyleSheet("font-weight: bold; color: #1a5e3a; font-size: 16px;")
        logo_layout.addWidget(logo_text)
        header_layout.addWidget(logo_container)
        header_layout.addStretch()
        
        if self.full_name and self.full_name != "Гость":
            text = f"ФИО: {self.full_name} ({self.role_title})"
        else:
            text = "ФИО: Гость"
            
        self.name_label = QLabel(text)
        self.name_label.setStyleSheet("font-weight: bold; font-size: 15px; color: #000000;")
        header_layout.addWidget(self.name_label)
        
        self.cart_btn = QPushButton("Корзина")
        self.cart_btn.setStyleSheet("QPushButton { background-color: #70B2AF; color: white; font-weight: bold; border-radius: 5px; padding: 6px 15px; } QPushButton:hover { background-color: #5c9694; }")
        self.cart_btn.clicked.connect(lambda: self.switch_page(1))
        header_layout.addWidget(self.cart_btn)
        
        self.logout_button = QPushButton("Выход")
        self.logout_button.setStyleSheet("QPushButton { background-color: #D2F6E7; color: #000000; font-weight: bold; border-radius: 5px; padding: 6px 15px; } QPushButton:hover { background-color: #b5e5d3; }")
        self.logout_button.clicked.connect(self.logout)
        header_layout.addWidget(self.logout_button)
        main_layout.addWidget(header_widget)

        # ВЕРХНИЕ КНОПКИ
        buttons_layout = QHBoxLayout()
        buttons_layout.setContentsMargins(0, 10, 0, 10)
        
        self.order_button = QPushButton("Купить товар")
        self.order_button.clicked.connect(self.buy_product)
        buttons_layout.addWidget(self.order_button)
        
        self.manager_button = QPushButton("Заказы (менеджер)")
        self.manager_button.clicked.connect(lambda: self.switch_page(2))
        buttons_layout.addWidget(self.manager_button)
        
        self.admin_button = QPushButton("Админ-панель")
        self.admin_button.clicked.connect(self.show_admin_panel)
        buttons_layout.addWidget(self.admin_button)
        
        buttons_layout.addStretch()
        main_layout.addLayout(buttons_layout)

        # СТЕК
        self.stacked_widget = QStackedWidget()
        self.catalog_page = self._create_catalog_page()
        self.cart_page = self._create_cart_page()
        self.orders_page = self._create_orders_page()
        self.stacked_widget.addWidget(self.catalog_page)
        self.stacked_widget.addWidget(self.cart_page)
        self.stacked_widget.addWidget(self.orders_page)
        self.stacked_widget.setCurrentIndex(0)
        main_layout.addWidget(self.stacked_widget)

        # НИЖНИЕ КНОПКИ
        bottom_nav_layout = QHBoxLayout()
        bottom_nav_layout.setContentsMargins(0, 10, 0, 0)
        self.back_button = QPushButton("Назад")
        self.back_button.clicked.connect(self.go_back)
        bottom_nav_layout.addWidget(self.back_button)
        self.btn_page2 = QPushButton("Стр. 2 (Корзина)")
        self.btn_page2.clicked.connect(lambda: self.switch_page(1))
        bottom_nav_layout.addWidget(self.btn_page2)
        self.btn_page3 = QPushButton("Стр. 3 (Заказы)")
        self.btn_page3.clicked.connect(lambda: self.switch_page(2))
        bottom_nav_layout.addWidget(self.btn_page3)
        bottom_nav_layout.addStretch()
        main_layout.addLayout(bottom_nav_layout)
        
        self.setCentralWidget(central)
        self.load_products()

    def _create_catalog_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        
        filters_layout = QHBoxLayout()
        filters_layout.setContentsMargins(0, 5, 0, 15)
        
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Поиск по названию...")
        self.search_input.textChanged.connect(self.load_products)
        self.search_input.setStyleSheet("padding: 8px; border: 1px solid #CCCCCC; border-radius: 5px;")
        
        self.filter_combo = QComboBox()
        self.filter_combo.addItem("Все категории")
        try:
            categories = self.db.get_categories()
            if categories:
                for cat in categories:
                    cat_name = cat[0] if isinstance(cat, (tuple, list)) else cat
                    if cat_name: self.filter_combo.addItem(str(cat_name))
            else: self.filter_combo.addItems(["Столы", "Стулья", "Диваны", "Текстиль", "Освещение"])
        except Exception as e:
            self.filter_combo.addItems(["Столы", "Стулья", "Диваны", "Текстиль", "Освещение"])
        self.filter_combo.currentIndexChanged.connect(self.load_products)
        
        self.sort_combo = QComboBox()
        self.sort_combo.addItems(["По возрастанию цены", "По убыванию цены"])
        self.sort_combo.currentIndexChanged.connect(self.load_products)
        
        self.filter_combo.setMinimumWidth(180)
        self.sort_combo.setMinimumWidth(200)
        
        filters_layout.addWidget(self.search_input, 1)
        filters_layout.addWidget(self.filter_combo)
        filters_layout.addWidget(self.sort_combo)
        layout.addLayout(filters_layout)
        
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet("QScrollArea { border: none; background-color: #F8F9FA; }")
        
        self.container = QWidget()
        self.container.setStyleSheet("background-color: #F8F9FA;")
        
        self.grid_layout = QGridLayout(self.container)
        self.grid_layout.setAlignment(Qt.AlignTop)
        self.grid_layout.setSpacing(10)
        
        self.scroll.setWidget(self.container)
        layout.addWidget(self.scroll)
        return page

    def _create_cart_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        
        title = QLabel("Корзина")
        title.setStyleSheet("font-size: 24px; font-weight: bold; color: #333333; margin-bottom: 10px;")
        layout.addWidget(title)

        self.cart_table = QTableWidget()
        self.cart_table.setColumnCount(6)
        self.cart_table.setHorizontalHeaderLabels(["Наименование", "Количество", "Цена", "Сумма", "ID", "SizeID"])
        
        header = self.cart_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Stretch)
        header.setDefaultAlignment(Qt.AlignCenter)
        
        self.cart_table.setStyleSheet("""
            QTableWidget { border: 1px solid #E0E0E0; background-color: #FFFFFF; border-radius: 5px; }
            QTableWidget::item { padding: 5px; color: #000000; }
        """)
        self.cart_table.verticalHeader().setDefaultSectionSize(45)
        self.cart_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.cart_table.setSelectionBehavior(QTableWidget.SelectRows)
        layout.addWidget(self.cart_table)

        layout.addSpacing(15)

        row1_layout = QHBoxLayout()
        change_label = QLabel("Новое количество:")
        change_label.setStyleSheet("font-weight: bold; color: #333333;")
        row1_layout.addWidget(change_label)

        self.change_quantity_spin = CustomSpinBox()
        self.change_quantity_spin.setMinimum(1)
        self.change_quantity_spin.setMaximum(999)
        self.change_quantity_spin.setStyleSheet("""
            QSpinBox { 
                border: 1px solid #CCCCCC; border-radius: 5px; padding: 4px 8px; 
                padding-right: 28px; background-color: #FFFFFF; color: #000000; 
                font-size: 14px; min-width: 80px; 
            } 
            QSpinBox:focus { border: 1px solid #70B2AF; }
        """)
        row1_layout.addWidget(self.change_quantity_spin)

        self.change_quantity_button = QPushButton("Изменить количество")
        self.change_quantity_button.setStyleSheet("QPushButton { background-color: #70B2AF; color: white; font-weight: bold; border-radius: 5px; padding: 8px 15px; } QPushButton:hover { background-color: #5c9694; }")
        self.change_quantity_button.clicked.connect(self.change_quantity)
        row1_layout.addWidget(self.change_quantity_button)
        
        row1_layout.addStretch()
        layout.addLayout(row1_layout)

        row2_layout = QHBoxLayout()
        self.remove_btn = QPushButton("Удалить выбранное")
        self.remove_btn.setStyleSheet("QPushButton { background-color: #ff4d4d; color: white; font-weight: bold; border-radius: 5px; padding: 10px; } QPushButton:hover { background-color: #cc0000; }")
        self.remove_btn.clicked.connect(self.remove_from_cart)
        row2_layout.addWidget(self.remove_btn)
        layout.addLayout(row2_layout)

        row3_layout = QHBoxLayout()
        status_label = QLabel("Статус заказа:")
        status_label.setStyleSheet("font-weight: bold; color: #333333;")
        row3_layout.addWidget(status_label)
        
        self.status_combo = QComboBox()
        self.status_combo.addItems(["Новый", "В обработке", "Выполнен"])
        self.status_combo.setStyleSheet("QComboBox { border: 1px solid #CCCCCC; border-radius: 5px; padding: 5px; background-color: #FFFFFF; color: #000000; font-size: 14px; }")
        row3_layout.addWidget(self.status_combo, 1)
        layout.addLayout(row3_layout)

        row4_layout = QHBoxLayout()
        self.total_label = QLabel("Итого: 0 ₽")
        self.total_label.setStyleSheet("font-size: 20px; font-weight: bold; color: #0B2C6F;")
        row4_layout.addWidget(self.total_label)
        
        row4_layout.addStretch()
        
        self.confirm_btn = QPushButton("Подтвердить заказ")
        self.confirm_btn.setStyleSheet("QPushButton { background-color: #28a745; color: white; font-weight: bold; border-radius: 5px; padding: 10px 20px; font-size: 15px; } QPushButton:hover { background-color: #218838; }")
        self.confirm_btn.clicked.connect(self.confirm_order)
        row4_layout.addWidget(self.confirm_btn)
        layout.addLayout(row4_layout)

        self.cart_table.setColumnHidden(4, True)
        self.cart_table.setColumnHidden(5, True)
        layout.addStretch()
        return page

    def add_to_cart(self, name, quantity, price, product_id, size_id):
        row = self.cart_table.rowCount()
        self.cart_table.insertRow(row)
        self.cart_table.setItem(row, 0, QTableWidgetItem(str(name)))
        self.cart_table.setItem(row, 1, QTableWidgetItem(str(quantity)))
        self.cart_table.setItem(row, 2, QTableWidgetItem(f"{price:.2f}"))
        self.cart_table.setItem(row, 3, QTableWidgetItem(f"{quantity * price:.2f}"))
        self.cart_table.setItem(row, 4, QTableWidgetItem(str(product_id)))
        self.cart_table.setItem(row, 5, QTableWidgetItem(str(size_id)))
        self.update_total()
        QMessageBox.information(self, "Успех", f"Товар '{name}' добавлен в корзину!")

    def change_quantity(self):
        row = self.cart_table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Ошибка", "Выберите строку для изменения")
            return
        try:
            new_quantity = self.change_quantity_spin.value()
            price = float(self.cart_table.item(row, 2).text())
            self.cart_table.setItem(row, 1, QTableWidgetItem(str(new_quantity)))
            self.cart_table.setItem(row, 3, QTableWidgetItem(f"{new_quantity * price:.2f}"))
            self.update_total()
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось изменить количество: {e}")

    def remove_from_cart(self):
        row = self.cart_table.currentRow()
        if row >= 0:
            self.cart_table.removeRow(row)
            self.update_total()
        else:
            QMessageBox.warning(self, "Ошибка", "Выберите строку для удаления")

    def update_total(self):
        total = 0
        for row in range(self.cart_table.rowCount()):
            item = self.cart_table.item(row, 3)
            if item:
                try: total += float(item.text())
                except ValueError: pass
        if self.cart_table.rowCount() == 0:
            self.total_label.setText("Итого: 0 ₽")
        else:
            self.total_label.setText(f"Итого: {total:.2f} ₽")

    def confirm_order(self):
        if self.cart_table.rowCount() == 0:
            QMessageBox.warning(self, "Ошибка", "Корзина пуста")
            return

        current_user_id = self.user_id
        conn = self.db.get_connection()
        if not conn: return

        try:
            with conn.cursor() as cursor:
                for row in range(self.cart_table.rowCount()):
                    product_id = int(self.cart_table.item(row, 4).text())
                    quantity = int(self.cart_table.item(row, 1).text())
                    cursor.execute("SELECT COALESCE(SUM(quantity), 0) FROM stock_items WHERE product_id = %s", (product_id,))
                    stock = cursor.fetchone()[0]
                    if stock < quantity:
                        QMessageBox.critical(self, "Ошибка", f"Недостаточно товара (ID {product_id}) на складе. В наличии: {stock} шт.")
                        return

                cursor.execute(
                    "INSERT INTO orders (order_date, user_id, status) VALUES (%s, %s, %s) RETURNING order_id",
                    (date.today(), current_user_id, self.status_combo.currentText())
                )
                order_id = cursor.fetchone()[0]

                for row in range(self.cart_table.rowCount()):
                    product_id = int(self.cart_table.item(row, 4).text())
                    size_id = int(self.cart_table.item(row, 5).text())
                    quantity = int(self.cart_table.item(row, 1).text())
                    price = float(self.cart_table.item(row, 2).text())

                    cursor.execute(
                        "INSERT INTO order_items (order_id, product_id, size_id, quantity, price) VALUES (%s, %s, %s, %s, %s)",
                        (order_id, product_id, size_id, quantity, price)
                    )
                    
                    cursor.execute("""
                        UPDATE stock_items 
                        SET quantity = quantity - %s 
                        WHERE product_id = %s AND size_id = %s
                    """, (quantity, product_id, size_id))
                    
                    if cursor.rowcount == 0:
                        remaining = quantity
                        while remaining > 0:
                            cursor.execute("SELECT ctid, quantity FROM stock_items WHERE product_id = %s AND quantity > 0 LIMIT 1", (product_id,))
                            row_data = cursor.fetchone()
                            if not row_data: break
                            row_ctid, row_qty = row_data
                            deduct = min(remaining, row_qty)
                            cursor.execute("UPDATE stock_items SET quantity = quantity - %s WHERE ctid = %s", (deduct, row_ctid))
                            remaining -= deduct

            conn.commit()
            QMessageBox.information(self, "Успех", f"Заказ №{order_id} успешно оформлен! Остатки обновлены.")
            
            self.cart_table.setRowCount(0)
            self.update_total()
            self.load_products()

        except Exception as e:
            conn.rollback()
            QMessageBox.critical(self, "Ошибка", f"Ошибка при сохранении заказа:\n{e}")
        finally:
            self.db.release_connection(conn)

    # ПАРА 40: СТИЛЬНАЯ ТАБЛИЦА ЗАКАЗОВ (С КОЛОНКОЙ СТАТУС)
    def _create_orders_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        
        self.panel_title = QLabel("Панель управления заказами")
        self.panel_title.setStyleSheet("font-size: 24px; font-weight: bold; color: #333333; margin-bottom: 15px;")
        self.panel_title.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.panel_title)

        top_buttons_layout = QHBoxLayout()
        top_buttons_layout.setContentsMargins(0, 0, 0, 10)
        
        self.add_order_button = QPushButton("Добавить заказ")
        self.add_order_button.setStyleSheet("QPushButton { background-color: #70B2AF; color: white; font-weight: bold; border-radius: 5px; padding: 8px 15px; } QPushButton:hover { background-color: #5c9694; }")
        self.add_order_button.clicked.connect(self.open_add_order_dialog)
        top_buttons_layout.addWidget(self.add_order_button)

        self.edit_order_button = QPushButton("Редактировать заказ")
        self.edit_order_button.setStyleSheet("QPushButton { background-color: #70B2AF; color: white; font-weight: bold; border-radius: 5px; padding: 8px 15px; } QPushButton:hover { background-color: #5c9694; }")
        self.edit_order_button.clicked.connect(self.open_edit_order_dialog)
        top_buttons_layout.addWidget(self.edit_order_button)

        self.delete_order_button = QPushButton("Удалить заказ")
        self.delete_order_button.setStyleSheet("QPushButton { background-color: #ff4d4d; color: white; font-weight: bold; border-radius: 5px; padding: 8px 15px; } QPushButton:hover { background-color: #cc0000; }")
        self.delete_order_button.clicked.connect(self.delete_selected_order)
        top_buttons_layout.addWidget(self.delete_order_button)
        
        top_buttons_layout.addStretch()
        layout.addLayout(top_buttons_layout)

        frame = QFrame()
        frame.setStyleSheet("QFrame { background-color: #FFFFFF; border: 1px solid #E0E0E0; border-radius: 8px; }")
        frame_layout = QVBoxLayout(frame)
        frame_layout.setContentsMargins(0, 0, 0, 0)

        # Ручные заголовки
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(15, 15, 15, 5)
        
        headers = ["Дата", "ФИО клиента", "Сумма", "Статус"]
        for text in headers:
            lbl = QLabel(text)
            lbl.setStyleSheet("font-weight: bold; color: #555; font-size: 14px;")
            header_layout.addWidget(lbl, 1)
            
        frame_layout.addLayout(header_layout)

        self.orders_table = QTableWidget()
        self.orders_table.setColumnCount(4)
        self.orders_table.setHorizontalHeaderLabels(headers)
        
        header = self.orders_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Stretch)
        header.setVisible(False) 
        
        self.orders_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.orders_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.orders_table.verticalHeader().setVisible(False) 
        self.orders_table.verticalHeader().setDefaultSectionSize(45)
        
        self.orders_table.setStyleSheet("""
            QTableWidget { border: none; background-color: #FFFFFF; }
            QTableWidget::item { padding: 8px; color: #000000; border-bottom: 1px solid #E0E0E0; }
        """)
        
        self.orders_table.cellClicked.connect(self.on_order_click)
        
        frame_layout.addWidget(self.orders_table)
        layout.addWidget(frame)

        self.details_frame = QFrame()
        self.details_frame.setStyleSheet("QFrame { background-color: #F8F9FA; border: 1px solid #E0E0E0; border-radius: 8px; padding: 15px; margin-top: 15px; }")
        details_layout = QVBoxLayout(self.details_frame)

        details_title = QLabel("Состав выбранного заказа:")
        details_title.setStyleSheet("font-size: 18px; font-weight: bold; color: #333333; margin-bottom: 10px;")
        details_layout.addWidget(details_title)

        d_header_layout = QHBoxLayout()
        d_header_layout.setContentsMargins(0, 0, 0, 5)
        for text in ["Наименование", "Количество", "Цена", "Сумма"]:
            lbl = QLabel(text)
            lbl.setStyleSheet("font-weight: bold; color: #555; font-size: 14px;")
            d_header_layout.addWidget(lbl, 1)
        details_layout.addLayout(d_header_layout)

        self.details_table = QTableWidget()
        self.details_table.setColumnCount(4)
        self.details_table.setHorizontalHeaderLabels(["Наименование", "Количество", "Цена", "Сумма"])
        
        d_header = self.details_table.horizontalHeader()
        d_header.setSectionResizeMode(QHeaderView.Stretch)
        d_header.setVisible(False)
        
        self.details_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.details_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.details_table.verticalHeader().setVisible(False)
        self.details_table.verticalHeader().setDefaultSectionSize(40)
        
        self.details_table.setStyleSheet("""
            QTableWidget { border: none; background-color: #FFFFFF; }
            QTableWidget::item { padding: 5px; color: #000000; border-bottom: 1px solid #E0E0E0; }
        """)
        
        details_layout.addWidget(self.details_table)

        self.order_total_label = QLabel("Итого по заказу: 0 ₽")
        self.order_total_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #0B2C6F; margin-top: 10px;")
        self.order_total_label.setAlignment(Qt.AlignRight)
        details_layout.addWidget(self.order_total_label)

        layout.addWidget(self.details_frame)
        self.details_frame.hide()

        layout.addStretch()
        return page

    def open_add_order_dialog(self):
        dialog = AddOrderDialog(self.db, self)
        if dialog.exec() == QDialog.Accepted:
            self.load_orders()

    def open_edit_order_dialog(self):
        if not self.selected_order_id:
            QMessageBox.warning(self, "Ошибка", "Сначала выберите заказ в таблице!")
            return
        dialog = EditOrderDialog(self.db, self.selected_order_id, self)
        if dialog.exec() == QDialog.Accepted:
            self.load_orders()
            self.load_order_details(self.selected_order_id)
            self.load_total(self.selected_order_id)

    def delete_selected_order(self):
        if not self.selected_order_id:
            QMessageBox.warning(self, "Ошибка", "Сначала выберите заказ в таблице!")
            return
            
        reply = QMessageBox.question(
            self, "Подтверждение", 
            f"Вы уверены, что хотите безвозвратно удалить заказ №{self.selected_order_id}?\nВсе товары будут возвращены на склад.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            return

        conn = self.db.get_connection()
        if not conn: return
        
        try:
            with conn.cursor() as cursor:
                # 1. Возвращаем товары на склад
                cursor.execute("""
                    UPDATE stock_items si
                    SET quantity = quantity + oi.quantity
                    FROM order_items oi
                    WHERE oi.order_id = %s AND oi.product_id = si.product_id AND oi.size_id = si.size_id
                """, (self.selected_order_id,))
                
                # 2. Удаляем позиции
                cursor.execute("DELETE FROM order_items WHERE order_id = %s", (self.selected_order_id,))
                
                # 3. Удаляем сам заказ
                cursor.execute("DELETE FROM orders WHERE order_id = %s", (self.selected_order_id,))
                
            conn.commit()
            QMessageBox.information(self, "Успех", "Заказ успешно удален, товары возвращены на склад.")
            self.selected_order_id = None
            self.details_frame.hide()
            self.load_orders()
            self.load_products()
        except Exception as e:
            conn.rollback()
            QMessageBox.critical(self, "Ошибка", f"Ошибка при удалении заказа:\n{e}")
        finally:
            self.db.release_connection(conn)

    def on_order_click(self, row, column):
        item = self.orders_table.item(row, 0)
        if not item:
            return
            
        clicked_order_id = item.data(Qt.UserRole)
        
        if self.details_frame.isVisible() and self.selected_order_id == clicked_order_id:
            self.details_frame.hide()
            self.selected_order_id = None
        else:
            self.selected_order_id = clicked_order_id
            self.load_order_details(self.selected_order_id)
            self.load_total(self.selected_order_id)
            self.details_frame.show()

    def load_order_details(self, order_id):
        if not order_id:
            return
            
        conn = self.db.get_connection()
        if not conn: return
        
        try:
            with conn.cursor() as cursor:
                cursor.execute("""
                    SELECT COALESCE(p.name, 'Товар удален') AS name,
                           oi.quantity, oi.price, (oi.quantity * oi.price) AS total
                    FROM order_items oi
                    LEFT JOIN products p ON oi.product_id = p.product_id
                    WHERE oi.order_id = %s
                """, (order_id,))
                items = cursor.fetchall()
                
                self.details_table.setRowCount(len(items))
                for row, item in enumerate(items):
                    name, qty, price, total = item
                    self.details_table.setItem(row, 0, QTableWidgetItem(str(name)))
                    self.details_table.setItem(row, 1, QTableWidgetItem(str(qty)))
                    self.details_table.setItem(row, 2, QTableWidgetItem(f"{price:.2f} ₽"))
                    self.details_table.setItem(row, 3, QTableWidgetItem(f"{total:.2f} ₽"))
                    
        except Exception as e:
            QMessageBox.warning(self, "Ошибка SQL", f"Не удалось загрузить состав заказа:\n{e}")
        finally:
            self.db.release_connection(conn)

    def load_total(self, order_id):
        if not order_id:
            return
            
        conn = self.db.get_connection()
        if not conn: return
        
        try:
            with conn.cursor() as cursor:
                cursor.execute("""
                    SELECT COALESCE(SUM(quantity * price), 0) AS total
                    FROM order_items
                    WHERE order_id = %s
                """, (order_id,))
                total = cursor.fetchone()[0]
                self.order_total_label.setText(f"Итого по заказу: {total:.2f} ₽")
        except Exception as e:
            QMessageBox.warning(self, "Ошибка SQL", f"Не удалось посчитать сумму:\n{e}")
        finally:
            self.db.release_connection(conn)

    # ЗАГРУЗКА ЗАКАЗОВ СО СТАТУСОМ (ПАРА 40) 
    def load_orders(self):
        conn = self.db.get_connection()
        if not conn: return
        try:
            with conn.cursor() as cursor:
                cursor.execute("""
                    SELECT o.order_id, o.order_date,
                           CONCAT_WS(' ', u.last_name, u.first_name, u.middle_name) AS full_name,
                           COALESCE(SUM(oi.quantity * oi.price), 0) AS total,
                           o.status
                    FROM orders o
                    LEFT JOIN users u ON o.user_id = u.user_id
                    LEFT JOIN order_items oi ON o.order_id = oi.order_id
                    GROUP BY o.order_id, u.last_name, u.first_name, u.middle_name, o.status
                    ORDER BY o.order_date DESC
                """)
                rows = cursor.fetchall()
                
                self.orders_table.setRowCount(len(rows))
                for row_idx, row_data in enumerate(rows):
                    o_id, o_date, full_name, total, status = row_data
                    
                    full_name_str = full_name if full_name else "Гость"
                    status_str = status if status else "Новый"

                    date_item = QTableWidgetItem(str(o_date))
                    date_item.setData(Qt.UserRole, o_id) 
                    
                    self.orders_table.setItem(row_idx, 0, date_item)
                    self.orders_table.setItem(row_idx, 1, QTableWidgetItem(str(full_name_str)))
                    self.orders_table.setItem(row_idx, 2, QTableWidgetItem(f"{total:.2f} ₽"))
                    self.orders_table.setItem(row_idx, 3, QTableWidgetItem(str(status_str)))
                    
        except Exception as e:
            QMessageBox.warning(self, "Ошибка SQL", f"Не удалось загрузить заказы:\n{e}")
        finally:
            self.db.release_connection(conn)

    def load_products(self):
        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            if item.widget(): item.widget().deleteLater()
            
        search_text = self.search_input.text().strip()
        category_text = self.filter_combo.currentText()
        sort_order = "ASC" if "возрастанию" in self.sort_combo.currentText() else "DESC"
        try:
            products = self.db.get_products(search_text, category_text, sort_order)
            if products:
                row = 0
                for index, product in enumerate(products):
                    card = create_card(product, index, self)
                    self.grid_layout.addWidget(card, row, 0)
                    row += 1
            else:
                error_label = QLabel("Товары не найдены")
                error_label.setAlignment(Qt.AlignCenter)
                self.grid_layout.addWidget(error_label, 0, 0)
        except Exception as e:
            error_label = QLabel(f"ОШИБКА SQL:\n{str(e)}")
            error_label.setAlignment(Qt.AlignCenter)
            error_label.setStyleSheet("color: red; font-weight: bold; font-size: 14px;")
            self.grid_layout.addWidget(error_label, 0, 0)

    def buy_product(self):
        self.confirm_order()

    def show_admin_panel(self):
        dialog = AdminPanelDialog(self.db, self)
        dialog.exec()

    def setup_role_interface(self):
        self.order_button.hide()
        self.manager_button.hide()
        self.admin_button.hide()
        self.add_order_button.hide()
        self.edit_order_button.hide()
        self.delete_order_button.hide()

        if self.role_id == 1: # Администратор
            self.manager_button.show()
            self.admin_button.show()
            self.add_order_button.show()
            self.edit_order_button.show()
            self.delete_order_button.show()
        elif self.role_id == 2: # Менеджер
            self.manager_button.show()
            self.add_order_button.show()
        elif self.role_id == 3: # Клиент
            self.order_button.show()
        else: # Гость
            pass

        print("-" * 40)
        print(f"Текущая роль: {self.role_title}")
        print("Кнопка 'Заказы' видна:", self.manager_button.isVisible())
        print("Кнопка 'Добавить' видна:", self.add_order_button.isVisible())
        print("Кнопка 'Редактировать' видна:", self.edit_order_button.isVisible())
        print("-" * 40)

    def logout(self):
        reply = QMessageBox.question(self, "Выход", "Вы уверены, что хотите выйти?", QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply == QMessageBox.Yes:
            self.login_window = LoginWindow(Database())
            self.login_window.show()
            self.close()

    def closeEvent(self, event):
        if self.db:
            self.db.close_all()
        event.accept()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("PP02")  
    db = Database()
    login_window = LoginWindow(db)
    login_window.show()
    sys.exit(app.exec())