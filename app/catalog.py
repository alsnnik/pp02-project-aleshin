import os
from PySide6.QtWidgets import QWidget, QHBoxLayout, QLabel, QPushButton, QVBoxLayout
from PySide6.QtGui import QPixmap
from PySide6.QtCore import Qt
from utils import get_resource_path, calculate_price_interior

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
    card.setFixedHeight(110) # Высота как в 1 столбце
    
    card_layout = QHBoxLayout(card)
    card_layout.setContentsMargins(10, 10, 15, 10)
    card_layout.setSpacing(15)

    # 1. Картинка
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
    
    image_label.setPixmap(pixmap.scaled(80, 80, Qt.KeepAspectRatio, Qt.SmoothTransformation))
    image_label.setFixedSize(80, 80)
    card_layout.addWidget(image_label, alignment=Qt.AlignVCenter)

    # 2. Текст (Название первым!)
    text_layout = QVBoxLayout()
    text_layout.setSpacing(3)
    text_layout.setAlignment(Qt.AlignVCenter)
    
    name_label = QLabel(f"{name}")
    name_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #000000;")
    name_label.setWordWrap(True)
    
    cat_label = QLabel(f"Категория: {category}")
    cat_label.setStyleSheet("color: #777777; font-size: 12px;")
    
    desc_label = QLabel(f"Производство: {manufacturer}")
    desc_label.setStyleSheet("color: #555555; font-size: 12px;")

    text_layout.addWidget(name_label)
    text_layout.addWidget(cat_label)
    text_layout.addWidget(desc_label)
    card_layout.addLayout(text_layout, stretch=1)

    # 3. Цена
    old_price = float(price)
    new_price = calculate_price_interior(product_id, old_price)
    discount_percent = (old_price - new_price) / old_price * 100 if old_price > 0 else 0
    
    price_layout = QVBoxLayout()
    price_layout.setSpacing(0)
    price_layout.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

    if discount_percent > 0:
        old_price_label = QLabel(f"<s>{old_price:.2f} ₽</s>")
        old_price_label.setStyleSheet("color: #ff0000; font-size: 12px; font-weight: bold;")
        old_price_label.setAlignment(Qt.AlignRight)
        price_layout.addWidget(old_price_label)

    new_price_label = QLabel(f"{new_price:.2f} ₽")
    new_price_label.setStyleSheet("color: #000000; font-weight: bold; font-size: 16px;")
    new_price_label.setAlignment(Qt.AlignRight)
    price_layout.addWidget(new_price_label)

    card_layout.addLayout(price_layout)

    # 4. Кнопка
    open_btn = QPushButton("Открыть")
    open_btn.setFixedSize(100, 30)
    open_btn.setStyleSheet("""
        QPushButton { background-color: #70B2AF; color: white; border-radius: 5px; font-size: 13px; font-weight: bold; }
        QPushButton:hover { background-color: #5c9694; }
    """)
    open_btn.clicked.connect(lambda: main_window.open_product_card(product))
    card_layout.addWidget(open_btn, alignment=Qt.AlignRight | Qt.AlignVCenter)

    if total_quantity <= 3:
        card.setStyleSheet("background-color: #ffd6d6; border: 1px solid #ff9999; border-radius: 8px;")
    else:
        card.setStyleSheet("background-color: #FFFFFF; border: 1px solid #E0E0E0; border-radius: 8px;")
        
    return card