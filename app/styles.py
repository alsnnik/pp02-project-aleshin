MAIN_STYLE = """
    QMainWindow { background-color: #FFFFFF; font-family: Calibri; }
    QPushButton { background-color: #70B2AF; color: #FFFFFF; font-family: Calibri; font-weight: bold; border-radius: 5px; padding: 5px 15px; }
    QPushButton:hover { background-color: #5c9694; }
    QLineEdit, QComboBox { border: 1px solid #CCCCCC; border-radius: 3px; padding: 5px; background-color: #FFFFFF; color: #000000; font-size: 13px; }
    QComboBox QAbstractItemView { background-color: #FFFFFF; color: #000000; selection-background-color: #70B2AF; selection-color: #FFFFFF; }
    QTableWidget { border: 1px solid #CCCCCC; background-color: #FFFFFF; gridline-color: #E0E0E0; color: #000000; }
    QHeaderView::section { background-color: #70B2AF; color: white; font-weight: bold; border: none; padding: 5px; }
"""

DIALOG_STYLE = """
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
"""