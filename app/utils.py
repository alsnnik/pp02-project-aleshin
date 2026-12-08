import os
from PySide6.QtWidgets import QSpinBox
from PySide6.QtGui import QPainter, QPolygon, QColor
from PySide6.QtCore import Qt, QPoint
from database import Database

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