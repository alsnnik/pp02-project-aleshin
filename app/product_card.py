import os
import shutil
import uuid
from pathlib import Path
import psycopg

from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox, QMessageBox, QFileDialog
from PySide6.QtGui import QPixmap
from PySide6.QtCore import Qt, QStandardPaths
from database import Database
from utils import get_resource_path, calculate_price_interior, CustomSpinBox
from styles import DIALOG_STYLE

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
        self.setStyleSheet(DIALOG_STYLE)
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        
        self.image_label = QLabel()
        self.image_label.setAlignment(Qt.AlignCenter)
        self._load_current_image()
        layout.addWidget(self.image_label)

        self.upload_btn = QPushButton("Загрузить изображение")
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

        self.description_label = QLabel(f"{self.manufacturer}. Категория: {self.category}. Доступно: {int(self.quantity)} шт.")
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
            QMessageBox.information(self, "Успех", "Изображение обновлено!")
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
        reply = QMessageBox.question(self, "Удаление", f"Вы уверены, что хотите удалить товар '{self.name}'?", QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply != QMessageBox.Yes: return

        conn = self.db.get_connection()
        if not conn: return

        try:
            with conn.cursor() as cursor:
                cursor.execute("DELETE FROM products WHERE product_id = %s", (self.p_id,))
            conn.commit()
            QMessageBox.information(self, "Успех", "Товар успешно удалён!")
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