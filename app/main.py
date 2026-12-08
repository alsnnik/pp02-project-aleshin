import sys
import os
from datetime import date

# 1. Пути
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "db"))

from database import Database
from login_window import LoginWindow

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QScrollArea, QPushButton, QMessageBox, QLineEdit, QComboBox,
    QTableWidget, QTableWidgetItem, QHeaderView, QStackedWidget
)
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtCore import Qt

# Импорты наших модулей
from styles import MAIN_STYLE
from utils import get_resource_path, CustomSpinBox
from product_card import ProductCard
from catalog import create_card
from admin_panel import AdminPanelDialog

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
        self.resize(850, 750)
        icon_path = get_resource_path("Мир интерьера.ico")
        self.setWindowIcon(QIcon(icon_path))
        self.setStyleSheet(MAIN_STYLE)
        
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
        main_layout.setContentsMargins(10, 10, 10, 10)

        # ШАПКА
        header_widget = QWidget()
        header_layout = QHBoxLayout(header_widget)
        header_layout.setContentsMargins(0, 0, 0, 0)
        logo_container = QWidget()
        logo_container.setStyleSheet("background-color: #D2F6E7; border-radius: 5px;")
        logo_layout = QHBoxLayout(logo_container)
        logo = QLabel()
        logo_path = get_resource_path("Мир интерьера.png")
        if os.path.exists(logo_path):
            logo.setPixmap(QPixmap(logo_path).scaled(40, 40, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        logo_layout.addWidget(logo)
        logo_text = QLabel("Мир интерьера")
        logo_text.setStyleSheet("font-weight: bold; color: #1a5e3a; font-size: 14px;")
        logo_layout.addWidget(logo_text)
        header_layout.addWidget(logo_container)
        header_layout.addStretch()
        
        if self.full_name and self.full_name != "Гость":
            text = f"ФИО: {self.full_name} ({self.role_title})"
        else:
            text = "ФИО: Гость"
            
        self.name_label = QLabel(text)
        self.name_label.setStyleSheet("font-weight: bold; font-size: 14px; color: #000000;")
        header_layout.addWidget(self.name_label)
        
        self.cart_btn = QPushButton("Корзина")
        self.cart_btn.setStyleSheet("QPushButton { background-color: #70B2AF; color: white; font-weight: bold; border-radius: 3px; padding: 5px 15px; } QPushButton:hover { background-color: #5c9694; }")
        self.cart_btn.clicked.connect(lambda: self.switch_page(1))
        header_layout.addWidget(self.cart_btn)
        self.logout_button = QPushButton("Выход")
        self.logout_button.setStyleSheet("QPushButton { background-color: #D2F6E7; color: #000000; font-weight: bold; border-radius: 3px; padding: 5px 15px; } QPushButton:hover { background-color: #b5e5d3; }")
        self.logout_button.clicked.connect(self.logout)
        header_layout.addWidget(self.logout_button)
        main_layout.addWidget(header_widget)

        line = QWidget()
        line.setFixedHeight(1)
        line.setStyleSheet("background-color: #E0E0E0;")
        main_layout.addWidget(line)

        # ВЕРХНИЕ КНОПКИ
        buttons_layout = QHBoxLayout()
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
        filters_layout.setContentsMargins(0, 10, 0, 10)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Поиск по названию...")
        self.search_input.textChanged.connect(self.load_products)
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
            print(f"Ошибка загрузки категорий: {e}")
            self.filter_combo.addItems(["Столы", "Стулья", "Диваны", "Текстиль", "Освещение"])
        self.filter_combo.currentIndexChanged.connect(self.load_products)
        self.sort_combo = QComboBox()
        self.sort_combo.addItems(["По возрастанию цены", "По убыванию цены"])
        self.sort_combo.currentIndexChanged.connect(self.load_products)
        self.filter_combo.setMinimumWidth(150)
        self.sort_combo.setMinimumWidth(180)
        filters_layout.addWidget(self.search_input, 1)
        filters_layout.addWidget(self.filter_combo)
        filters_layout.addWidget(self.sort_combo)
        layout.addLayout(filters_layout)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet("QScrollArea { border: none; background-color: #FFFFFF; }")
        self.container = QWidget()
        self.container.setStyleSheet("background-color: #FFFFFF;")
        self.list_layout = QVBoxLayout(self.container)
        self.list_layout.setAlignment(Qt.AlignTop)
        self.list_layout.setSpacing(10)
        self.scroll.setWidget(self.container)
        layout.addWidget(self.scroll)
        return page

    def _create_cart_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        title = QLabel("Корзина")
        title.setStyleSheet("font-size: 20px; font-weight: bold; color: #0B2C6F; margin-bottom: 10px;")
        layout.addWidget(title)

        self.cart_table = QTableWidget()
        self.cart_table.setColumnCount(6)
        self.cart_table.setHorizontalHeaderLabels(["Наименование", "Количество", "Цена", "Сумма", "ID", "SizeID"])
        self.cart_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.cart_table.setStyleSheet("QTableWidget { color: #000000; background-color: #FFFFFF; } QTableWidget::item { color: #000000; }")
        layout.addWidget(self.cart_table)

        bottom_layout = QHBoxLayout()
        change_label = QLabel("Новое кол-во:")
        change_label.setStyleSheet("font-weight: bold; color: #000000;")
        bottom_layout.addWidget(change_label)

        self.change_quantity_spin = CustomSpinBox()
        self.change_quantity_spin.setMinimum(1)
        self.change_quantity_spin.setMaximum(999)
        self.change_quantity_spin.setStyleSheet("QSpinBox { border: 1px solid #CCCCCC; border-radius: 5px; padding: 4px 8px; padding-right: 28px; background-color: #FFFFFF; color: #000000; font-size: 14px; min-width: 60px; } QSpinBox:focus { border: 1px solid #70B2AF; }")
        bottom_layout.addWidget(self.change_quantity_spin)

        self.change_quantity_button = QPushButton("Изменить")
        self.change_quantity_button.setStyleSheet("QPushButton { background-color: #70B2AF; color: white; font-weight: bold; border-radius: 5px; padding: 8px; } QPushButton:hover { background-color: #5c9694; }")
        self.change_quantity_button.clicked.connect(self.change_quantity)
        bottom_layout.addWidget(self.change_quantity_button)

        self.remove_btn = QPushButton("Удалить")
        self.remove_btn.setStyleSheet("QPushButton { background-color: #70B2AF; color: white; font-weight: bold; border-radius: 5px; padding: 8px; } QPushButton:hover { background-color: #5c9694; }")
        self.remove_btn.clicked.connect(self.remove_from_cart)
        bottom_layout.addWidget(self.remove_btn)

        bottom_layout.addStretch()
        self.total_label = QLabel("Итого: 0 ₽")
        self.total_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #0B2C6F; margin-right: 15px;")
        bottom_layout.addWidget(self.total_label)

        self.confirm_btn = QPushButton("Подтвердить заказ")
        self.confirm_btn.setStyleSheet("QPushButton { background-color: #70B2AF; color: white; font-weight: bold; border-radius: 5px; padding: 8px 15px; } QPushButton:hover { background-color: #5c9694; }")
        self.confirm_btn.clicked.connect(self.confirm_order)
        bottom_layout.addWidget(self.confirm_btn)
        layout.addLayout(bottom_layout)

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
        if not conn:
            QMessageBox.critical(self, "Ошибка", "Нет подключения к БД")
            return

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
                    (date.today(), current_user_id, "Новый")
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
                        WHERE ctid = (
                            SELECT ctid FROM stock_items 
                            WHERE product_id = %s AND quantity >= %s 
                            LIMIT 1
                        )
                    """, (quantity, product_id, quantity))
                    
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

    # ПАРА 34: ВЛОЖЕННЫЙ QStackedWidget ДЛЯ РОЛЕЙ 
    def _create_orders_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        title = QLabel("Заказы")
        title.setStyleSheet("font-size: 20px; font-weight: bold; color: #0B2C6F; margin-bottom: 10px;")
        layout.addWidget(title)

        self.role_stack = QStackedWidget()

        # Страница Менеджера
        self.manager_page = QWidget()
        manager_layout = QVBoxLayout(self.manager_page)
        self.orders_table = QTableWidget()
        self.orders_table.setColumnCount(4)
        self.orders_table.setHorizontalHeaderLabels(["order_id", "order_date", "user_id", "status"])
        self.orders_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        manager_layout.addWidget(self.orders_table)

        # Страница Администратора
        self.admin_page = QWidget()
        admin_layout = QVBoxLayout(self.admin_page)
        self.admin_orders_table = QTableWidget()
        self.admin_orders_table.setColumnCount(4)
        self.admin_orders_table.setHorizontalHeaderLabels(["order_id", "order_date", "user_id", "status"])
        self.admin_orders_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        admin_layout.addWidget(self.admin_orders_table)

        self.delete_order_btn = QPushButton("Удалить выбранный заказ")
        self.delete_order_btn.setStyleSheet("QPushButton { background-color: #ff4d4d; color: white; font-weight: bold; border-radius: 5px; padding: 8px; } QPushButton:hover { background-color: #cc0000; }")
        self.delete_order_btn.clicked.connect(self.delete_order)
        admin_layout.addWidget(self.delete_order_btn)

        self.role_stack.addWidget(self.manager_page)
        self.role_stack.addWidget(self.admin_page)

        layout.addWidget(self.role_stack)
        layout.addStretch()
        return page

    def delete_order(self):
        row = self.admin_orders_table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Ошибка", "Выберите заказ для удаления")
            return
        order_id = int(self.admin_orders_table.item(row, 0).text())
        reply = QMessageBox.question(self, "Удаление", f"Вы уверены, что хотите удалить заказ №{order_id}?", QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply != QMessageBox.Yes: return

        conn = self.db.get_connection()
        if not conn: return
        try:
            with conn.cursor() as cursor:
                cursor.execute("DELETE FROM order_items WHERE order_id = %s", (order_id,))
                cursor.execute("DELETE FROM orders WHERE order_id = %s", (order_id,))
            conn.commit()
            QMessageBox.information(self, "Успех", "Заказ успешно удалён!")
            self.load_orders()
        except Exception as e:
            conn.rollback()
            QMessageBox.critical(self, "Ошибка", f"Не удалось удалить заказ:\n{e}")
        finally:
            self.db.release_connection(conn)

    def load_orders(self):
        conn = self.db.get_connection()
        if not conn: return
        try:
            with conn.cursor() as cursor:
                cursor.execute("SELECT order_id, order_date, user_id, status FROM orders ORDER BY order_id DESC")
                rows = cursor.fetchall()
                
                self.orders_table.setRowCount(len(rows))
                self.admin_orders_table.setRowCount(len(rows))
                
                for row_idx, row_data in enumerate(rows):
                    o_id, o_date, u_id, status = row_data
                    u_id_str = str(u_id) if u_id is not None else "Гость"
                    status_str = str(status) if status is not None else "Новый"

                    self.orders_table.setItem(row_idx, 0, QTableWidgetItem(str(o_id)))
                    self.orders_table.setItem(row_idx, 1, QTableWidgetItem(str(o_date)))
                    self.orders_table.setItem(row_idx, 2, QTableWidgetItem(u_id_str))
                    self.orders_table.setItem(row_idx, 3, QTableWidgetItem(status_str))

                    self.admin_orders_table.setItem(row_idx, 0, QTableWidgetItem(str(o_id)))
                    self.admin_orders_table.setItem(row_idx, 1, QTableWidgetItem(str(o_date)))
                    self.admin_orders_table.setItem(row_idx, 2, QTableWidgetItem(u_id_str))
                    self.admin_orders_table.setItem(row_idx, 3, QTableWidgetItem(status_str))
        except Exception as e:
            QMessageBox.warning(self, "Ошибка SQL", f"Не удалось загрузить заказы:\n{e}")
        finally:
            self.db.release_connection(conn)

    def load_products(self):
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            if item.widget(): item.widget().deleteLater()
        search_text = self.search_input.text().strip()
        category_text = self.filter_combo.currentText()
        sort_order = "ASC" if "возрастанию" in self.sort_combo.currentText() else "DESC"
        try:
            products = self.db.get_products(search_text, category_text, sort_order)
            if products:
                for index, product in enumerate(products):
                    self.list_layout.addWidget(create_card(product, index, self))
            else:
                error_label = QLabel("Товары не найдены")
                error_label.setAlignment(Qt.AlignCenter)
                self.list_layout.addWidget(error_label)
        except Exception as e:
            error_label = QLabel(f"ОШИБКА SQL:\n{str(e)}")
            error_label.setAlignment(Qt.AlignCenter)
            error_label.setStyleSheet("color: red; font-weight: bold; font-size: 14px;")
            self.list_layout.addWidget(error_label)
        self.list_layout.addStretch()

    def buy_product(self):
        self.confirm_order()

    def show_admin_panel(self):
        dialog = AdminPanelDialog(self.db, self)
        dialog.exec()

    # ПАРА 34: РАЗГРАНИЧЕНИЕ ДОСТУПА 
    def setup_role_interface(self):
        self.order_button.hide()
        self.manager_button.hide()
        self.admin_button.hide()

        if self.role_id == 1: # Администратор
            self.admin_button.show()
            self.manager_button.show()
            self.role_stack.setCurrentIndex(1)
        elif self.role_id == 2: # Менеджер
            self.manager_button.show()
            self.role_stack.setCurrentIndex(0)
        elif self.role_id == 3: # Клиент
            self.order_button.show()
            self.role_stack.setCurrentIndex(0)
        else: # Гость
            self.role_stack.setCurrentIndex(0)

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