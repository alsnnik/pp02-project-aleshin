import sys
import os
import shutil
import uuid
from pathlib import Path
from datetime import date
import psycopg

# 1. СНАЧАЛА добавляем путь к корню проекта
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) + "/src/db")
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(project_root, "src", "db"))

# 2. И только ПОТОМ делаем импорты
from database import Database
from login_window import LoginWindow

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QScrollArea, QPushButton, QMessageBox, QLineEdit, QComboBox, QDialog,
    QTableWidget, QTableWidgetItem, QHeaderView, QStackedWidget, QSpinBox,
    QFileDialog
)
from PySide6.QtGui import QIcon, QPixmap, QPainter, QPolygon, QColor
from PySide6.QtCore import Qt, QStandardPaths, QPoint

DISCOUNT_RATE = 0.75

class CustomSpinBox(QSpinBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setButtonSymbols(QSpinBox.NoButtons)
        
    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        painter.setPen(QColor("#E0E0E0"))
        painter.drawLine(w - 24, 4, w - 24, h - 4)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#666666"))
        painter.drawPolygon(QPolygon([QPoint(w - 17, 12), QPoint(w - 11, 12), QPoint(w - 14, 8)]))
        painter.drawPolygon(QPolygon([QPoint(w - 17, h - 12), QPoint(w - 11, h - 12), QPoint(w - 14, h - 8)]))
        painter.end()

    def mousePressEvent(self, event):
        w, h = self.width(), self.height()
        x, y = event.position().x(), event.position().y()
        if x > w - 24:
            if y < h / 2:
                self.stepUp()
            else:
                self.stepDown()
            event.accept()
        else:
            super().mousePressEvent(event)

def get_resource_path(filename):
    current_dir = os.path.dirname(os.path.abspath(__file__))
    possible_paths = [
        os.path.join(current_dir, "resources", filename),
        os.path.join(os.path.dirname(current_dir), "resources", filename),
        os.path.join(os.path.dirname(os.path.dirname(current_dir)), "resources", filename)
    ]
    for path in possible_paths:
        if os.path.exists(path):
            return path
    return possible_paths[0]

def calculate_price_interior(item_id, base_price):
    try:
        temp_db = Database()
        conn = temp_db.get_connection()
        if conn is None:
            return base_price
        with conn.cursor() as cursor:
            query = """
                SELECT COUNT(*) 
                FROM order_items oi
                JOIN orders o ON oi.order_id = o.order_id
                WHERE oi.product_id = %s 
                AND o.order_date >= date_trunc('month', CURRENT_DATE - INTERVAL '1 month')
                AND o.order_date < date_trunc('month', CURRENT_DATE)
            """
            cursor.execute(query, (item_id,))
            orders_count = cursor.fetchone()[0]
        temp_db.release_connection(conn)
        return round(base_price * DISCOUNT_RATE, 2) if orders_count == 0 else base_price
    except Exception as e:
        print(f"Ошибка БД (расчет скидки): {e}")
        return base_price

class ProductCard(QDialog):
    def __init__(self, product_data, parent=None):
        super().__init__(parent)
        self.product_data = product_data
        self.p_id = product_data[0]
        self.name = product_data[1]
        self.category = product_data[2]
        self.manufacturer = product_data[3] if product_data[3] else "Без бренда"
        self.price = product_data[4]
        self.quantity = product_data[5]
        self.image_path = product_data[6] if len(product_data) > 6 else None
        self.main_window = parent
        self.db = parent.db if parent is not None else Database()

        self.setWindowTitle("Карточка товара")
        self.resize(380, 750)
        self.setStyleSheet("""
            QDialog { background-color: #FFFFFF; }
            QLabel { color: #000000; font-family: Calibri; font-size: 13px; }
            QComboBox, QSpinBox {
                border: 1px solid #CCCCCC; border-radius: 5px;
                padding: 5px; background-color: #FFFFFF;
                color: #000000; font-size: 14px;
            }
            QPushButton {
                background-color: #70B2AF; color: #FFFFFF;
                border-radius: 5px; padding: 8px;
                font-size: 14px; font-weight: bold;
            }
            QPushButton:hover { background-color: #5c9694; }
            QPushButton#btnClose { background-color: #E0E0E0; color: #333333; }
            QPushButton#btnClose:hover { background-color: #CCCCCC; }
            QPushButton#btnDelete { background-color: #ff4d4d; color: #FFFFFF; padding: 10px; font-size: 15px; }
            QPushButton#btnDelete:hover { background-color: #cc0000; }
        """)
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        
        self.image_label = QLabel()
        self.image_label.setAlignment(Qt.AlignCenter)
        self._load_current_image()
        layout.addWidget(self.image_label)

        self.upload_btn = QPushButton("Загрузить изображение")
        self.upload_btn.setObjectName("btnUpload")
        self.upload_btn.clicked.connect(self.load_image)
        layout.addWidget(self.upload_btn)

        self.name_label = QLabel(f"<b>{self.name}</b>")
        self.name_label.setStyleSheet("color: #0B2C6F; font-size: 18px; font-weight: bold;")
        self.name_label.setAlignment(Qt.AlignCenter)
        self.name_label.setWordWrap(True)
        layout.addWidget(self.name_label)

        new_price = calculate_price_interior(self.p_id, float(self.price))
        self.price_label = QLabel(f"Цена: {new_price:.2f} ₽ (Остаток: {int(self.quantity)})")
        self.price_label.setStyleSheet("color: #005A2F; font-size: 15px; font-weight: bold;")
        self.price_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.price_label)

        self.description_label = QLabel(
            f"{self.manufacturer}. Категория: {self.category}. Доступно для покупки: {int(self.quantity)} шт."
        )
        self.description_label.setWordWrap(True)
        self.description_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.description_label)

        layout.addWidget(QLabel("<b>Выберите вариант:</b>"))
        self.size_combo = QComboBox()
        self.size_combo.addItems(["Выпуск 1", "Выпуск 2", "Выпуск 3"])
        layout.addWidget(self.size_combo)

        layout.addWidget(QLabel("<b>Количество:</b>"))
        self.quantity_spin = CustomSpinBox()
        self.quantity_spin.setMinimum(1)
        self.quantity_spin.setMaximum(int(self.quantity) if self.quantity > 0 else 1)
        layout.addWidget(self.quantity_spin)

        buttons_layout = QHBoxLayout()
        self.add_button = QPushButton("Добавить в корзину")
        self.add_button.clicked.connect(self.add_selected_to_cart)
        buttons_layout.addWidget(self.add_button)
        
        self.close_button = QPushButton("Закрыть")
        self.close_button.setObjectName("btnClose")
        self.close_button.clicked.connect(self.accept)
        buttons_layout.addWidget(self.close_button)
        layout.addLayout(buttons_layout)

        self.delete_button = QPushButton("Удалить товар")
        self.delete_button.setObjectName("btnDelete")
        self.delete_button.clicked.connect(self.delete_product)
        layout.addWidget(self.delete_button)

        if self.quantity == 0:
            self.add_button.setEnabled(False)
            self.add_button.setText("Нет в наличии")

    def _load_current_image(self):
        pixmap = None
        if self.image_path and os.path.exists(self.image_path):
            pixmap = QPixmap(self.image_path)
        if pixmap is None or pixmap.isNull():
            img_name = f"IMG_13_{self.p_id:03d}.png"
            fallback_path = get_resource_path("picture.png")
            img_path = get_resource_path(img_name)
            if os.path.exists(img_path):
                pixmap = QPixmap(img_path)
            else:
                pixmap = QPixmap(fallback_path)
        self.image_label.setPixmap(pixmap.scaled(180, 180, Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def load_image(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Выберите изображение", "", "Images (*.png *.jpg *.jpeg)")
        if not file_path: return
        if QPixmap(file_path).isNull():
            QMessageBox.warning(self, "Ошибка", "Файл не является изображением")
            return
        base_dir = QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation)
        target_dir = Path(base_dir) / "images"
        target_dir.mkdir(parents=True, exist_ok=True)
        new_filename = uuid.uuid4().hex + Path(file_path).suffix
        target_path = target_dir / new_filename
        conn = self.db.get_connection()
        if not conn: return
        try:
            shutil.copy2(file_path, target_path)
            with conn.cursor() as cursor:
                cursor.execute("UPDATE products SET image_path = %s WHERE product_id = %s", (str(target_path), self.p_id))
                if cursor.rowcount != 1:
                    raise ValueError("Товар не найден в БД")
            conn.commit()
            self.image_path = str(target_path)
            self._load_current_image()
            QMessageBox.information(self, "Успех", "Изображение успешно обновлено!")
        except Exception as e:
            conn.rollback()
            if target_path.exists(): target_path.unlink()
            QMessageBox.critical(self, "Ошибка сохранения", str(e))
        finally:
            self.db.release_connection(conn)

    def add_selected_to_cart(self):
        qty = self.quantity_spin.value()
        actual_price = calculate_price_interior(self.p_id, float(self.price))
        selected_size_id = self.size_combo.currentIndex() + 1 
        self.main_window.add_to_cart(self.name, qty, actual_price, self.p_id, selected_size_id)
        self.accept()

    def delete_product(self):
        reply = QMessageBox.question(
            self, "Удаление", f"Вы уверены, что хотите удалить товар '{self.name}'?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            return

        conn = self.db.get_connection()
        if not conn:
            QMessageBox.critical(self, "Ошибка", "Нет подключения к БД")
            return

        try:
            with conn.cursor() as cursor:
                cursor.execute("DELETE FROM products WHERE product_id = %s", (self.p_id,))
            
            conn.commit()
            QMessageBox.information(self, "Успех", "Товар успешно удалён из базы данных!")
            
            self.main_window.load_products()
            self.accept()

        except psycopg.errors.ForeignKeyViolation:
            conn.rollback()
            QMessageBox.critical(self, "Ошибка", "Товар нельзя удалить: он есть в заказах.")
        except Exception as e:
            conn.rollback()
            QMessageBox.critical(self, "Ошибка", f"Ошибка при удалении: {e}")
        finally:
            self.db.release_connection(conn)


class ClickableCard(QWidget):
    def __init__(self, product_data, click_callback):
        super().__init__()
        self.product_data = product_data
        self.click_callback = click_callback
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_StyledBackground, True)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.click_callback(self.product_data)


def create_card(product, index, main_window):
    product_id, name, category, manufacturer, price, total_quantity = product[:6]
    image_path = product[6] if len(product) > 6 else None
    if not manufacturer: manufacturer = "Без бренда"
    card = ClickableCard(product, main_window.open_product_card)
    card.setFixedHeight(110)
    card_layout = QHBoxLayout()
    card_layout.setContentsMargins(10, 10, 15, 10)
    card_layout.setSpacing(15)

    image_label = QLabel()
    pixmap = None
    if image_path and os.path.exists(image_path):
        pixmap = QPixmap(image_path)
    if pixmap is None or pixmap.isNull():
        img_name = f"IMG_13_{product_id:03d}.png"
        img_path = get_resource_path(img_name)
        fallback_path = get_resource_path("picture.png")
        if os.path.exists(img_path): pixmap = QPixmap(img_path)
        else: pixmap = QPixmap(fallback_path)
    image_label.setPixmap(pixmap.scaled(90, 90, Qt.KeepAspectRatio, Qt.SmoothTransformation))
    image_label.setFixedSize(90, 90)
    image_label.setStyleSheet("background-color: transparent;")
    card_layout.addWidget(image_label, alignment=Qt.AlignVCenter)

    text_layout = QVBoxLayout()
    text_layout.setSpacing(5)
    text_layout.setAlignment(Qt.AlignVCenter)
    name_label = QLabel(f"{manufacturer} | {name}")
    name_label.setStyleSheet("font-size: 14px; font-weight: bold; color: #0B2C6F; background-color: transparent;")
    cat_label = QLabel(f"ID Категории: {category}")
    cat_label.setStyleSheet("color: #333333; font-size: 12px; background-color: transparent;")
    qty_label = QLabel(f"Доступно для покупки: {int(total_quantity)} шт.")
    qty_label.setStyleSheet("color: #333333; font-size: 12px; background-color: transparent;")
    text_layout.addWidget(name_label)
    text_layout.addWidget(cat_label)
    text_layout.addWidget(qty_label)
    card_layout.addLayout(text_layout, stretch=1)

    old_price = float(price)
    new_price = calculate_price_interior(product_id, old_price)
    discount_percent = (old_price - new_price) / old_price * 100 if old_price > 0 else 0
    price_layout = QVBoxLayout()
    price_layout.setSpacing(2)
    price_layout.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
    old_price_label = QLabel(f"<s>{old_price:.2f} ₽</s>")
    old_price_label.setStyleSheet("color: red; font-size: 12px; background-color: transparent;")
    price_layout.addWidget(old_price_label, alignment=Qt.AlignRight)
    new_price_label = QLabel(f"{new_price:.2f} ₽")
    if discount_percent > 0:
        new_price_label.setStyleSheet("color: #005A2F; font-weight: bold; font-size: 16px; background-color: transparent;")
    else:
        new_price_label.setStyleSheet("color: black; font-weight: bold; font-size: 16px; background-color: transparent;")
    price_layout.addWidget(new_price_label, alignment=Qt.AlignRight)
    old_price_label.setVisible(discount_percent > 0)
    card_layout.addLayout(price_layout)

    # 🔥 ДОБАВЛЕНА КНОПКА "ОТКРЫТЬ" 🔥
    open_btn = QPushButton("Открыть")
    open_btn.setStyleSheet("QPushButton { background-color: #70B2AF; color: white; border-radius: 5px; padding: 5px 15px; font-weight: bold; } QPushButton:hover { background-color: #5c9694; }")
    open_btn.setFixedWidth(100)
    open_btn.clicked.connect(lambda: main_window.open_product_card(product))
    card_layout.addWidget(open_btn, alignment=Qt.AlignRight | Qt.AlignVCenter)

    card.setLayout(card_layout)

    if total_quantity <= 3:
        card.setStyleSheet("background-color: #ff8080; border: none; border-radius: 5px;")
    else:
        card.setStyleSheet("background-color: #FFFFFF; border: 1px solid #CCCCCC; border-radius: 5px;")
    return card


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
        self.setStyleSheet("""
            QMainWindow { background-color: #FFFFFF; font-family: Calibri; }
            QPushButton { background-color: #70B2AF; color: #FFFFFF; font-family: Calibri; font-weight: bold; border-radius: 5px; padding: 5px 15px; }
            QPushButton:hover { background-color: #5c9694; }
            QLineEdit, QComboBox { border: 1px solid #CCCCCC; border-radius: 3px; padding: 5px; background-color: #FFFFFF; color: #000000; font-size: 13px; }
            QComboBox QAbstractItemView { background-color: #FFFFFF; color: #000000; selection-background-color: #70B2AF; selection-color: #FFFFFF; }
            QTableWidget { border: 1px solid #CCCCCC; background-color: #FFFFFF; gridline-color: #E0E0E0; color: #000000; }
            QHeaderView::section { background-color: #70B2AF; color: white; font-weight: bold; border: none; padding: 5px; }
        """)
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

        self.stacked_widget = QStackedWidget()
        self.catalog_page = self._create_catalog_page()
        self.cart_page = self._create_cart_page()
        self.orders_page = self._create_orders_page()
        self.stacked_widget.addWidget(self.catalog_page)
        self.stacked_widget.addWidget(self.cart_page)
        self.stacked_widget.addWidget(self.orders_page)
        self.stacked_widget.setCurrentIndex(0)
        main_layout.addWidget(self.stacked_widget)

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

    def _create_orders_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        title = QLabel("Заказы")
        title.setStyleSheet("font-size: 20px; font-weight: bold; color: #0B2C6F; margin-bottom: 10px;")
        layout.addWidget(title)
        
        self.orders_table = QTableWidget()
        self.orders_table.setColumnCount(4)
        self.orders_table.setHorizontalHeaderLabels(["order_id", "order_date", "user_id", "status"])
        self.orders_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        layout.addWidget(self.orders_table)

        self.clear_orders_btn = QPushButton("Очистить все заказы")
        self.clear_orders_btn.setStyleSheet("""
            QPushButton { background-color: #ff4d4d; color: white; font-weight: bold; border-radius: 5px; padding: 8px; margin-top: 10px; }
            QPushButton:hover { background-color: #cc0000; }
        """)
        self.clear_orders_btn.clicked.connect(self.clear_all_orders)
        layout.addWidget(self.clear_orders_btn)

        return page

    def clear_all_orders(self):
        reply = QMessageBox.question(
            self, "Очистка заказов", "Вы уверены, что хотите удалить ВСЕ заказы? Это действие нельзя отменить.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            return

        conn = self.db.get_connection()
        if not conn:
            return

        try:
            with conn.cursor() as cursor:
                cursor.execute("DELETE FROM order_items;")
                cursor.execute("DELETE FROM orders;")
            conn.commit()
            QMessageBox.information(self, "Успех", "Все заказы успешно удалены!")
            self.load_orders()
        except Exception as e:
            conn.rollback()
            QMessageBox.critical(self, "Ошибка", f"Не удалось очистить заказы:\n{e}")
        finally:
            self.db.release_connection(conn)

    def load_orders(self):
        conn = self.db.get_connection()
        if not conn:
            QMessageBox.warning(self, "Ошибка", "Нет подключения к БД")
            return

        try:
            with conn.cursor() as cursor:
                cursor.execute("""
                    SELECT order_id, order_date, user_id, status 
                    FROM orders 
                    ORDER BY order_id DESC
                """)
                rows = cursor.fetchall()

                self.orders_table.setRowCount(len(rows))
                for row_idx, row_data in enumerate(rows):
                    o_id, o_date, u_id, status = row_data
                    
                    u_id_str = str(u_id) if u_id is not None else "Гость"
                    status_str = str(status) if status is not None else "Новый"

                    self.orders_table.setItem(row_idx, 0, QTableWidgetItem(str(o_id)))
                    self.orders_table.setItem(row_idx, 1, QTableWidgetItem(str(o_date)))
                    self.orders_table.setItem(row_idx, 2, QTableWidgetItem(u_id_str))
                    self.orders_table.setItem(row_idx, 3, QTableWidgetItem(status_str))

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
        conn = self.db.get_connection()
        if not conn:
            QMessageBox.warning(self, "Ошибка", "Нет подключения к БД")
            return

        try:
            with conn.cursor() as cursor:
                cursor.execute("""
                    SELECT user_id, last_name, first_name, login, role_id 
                    FROM users 
                    ORDER BY user_id ASC
                """)
                users = cursor.fetchall()
        except Exception as e:
            conn.rollback()
            QMessageBox.warning(self, "Ошибка SQL", f"Ошибка загрузки пользователей: {e}")
            return
        finally:
            self.db.release_connection(conn)

        dialog = QDialog(self)
        dialog.setWindowTitle("Админ-панель: Пользователи")
        dialog.resize(600, 400)
        layout = QVBoxLayout(dialog)
        table = QTableWidget()
        table.setColumnCount(5)
        table.setHorizontalHeaderLabels(["ID", "Фамилия", "Имя", "Логин", "Роль"])
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.setRowCount(len(users))
        
        role_names = {1: "Администратор", 2: "Менеджер", 3: "Клиент"}

        for row, user in enumerate(users):
            u_id, last_name, first_name, login, role_id = user
            role_str = role_names.get(role_id, str(role_id) if role_id else "")
            
            table.setItem(row, 0, QTableWidgetItem(str(u_id) if u_id else ""))
            table.setItem(row, 1, QTableWidgetItem(str(last_name) if last_name else ""))
            table.setItem(row, 2, QTableWidgetItem(str(first_name) if first_name else ""))
            table.setItem(row, 3, QTableWidgetItem(str(login) if login else ""))
            table.setItem(row, 4, QTableWidgetItem(role_str))
            
        layout.addWidget(table)
        dialog.exec()

    def setup_role_interface(self):
        self.order_button.hide()
        self.manager_button.hide()
        self.admin_button.hide()
        if self.role_id == 1:
            self.admin_button.show()
            self.manager_button.show()
        elif self.role_id == 2:
            self.manager_button.show()
        elif self.role_id == 3:
            self.order_button.show()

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