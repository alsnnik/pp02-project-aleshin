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