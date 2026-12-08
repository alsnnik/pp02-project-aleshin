from PySide6.QtWidgets import QDialog, QVBoxLayout, QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox

class AdminPanelDialog(QDialog):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.setWindowTitle("Админ-панель: Пользователи")
        self.resize(600, 400)
        
        layout = QVBoxLayout(self)
        table = QTableWidget()
        table.setColumnCount(5)
        table.setHorizontalHeaderLabels(["ID", "Фамилия", "Имя", "Логин", "Роль"])
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        
        conn = self.db.get_connection()
        if not conn: return
        try:
            with conn.cursor() as cursor:
                cursor.execute("SELECT user_id, last_name, first_name, login, role_id FROM users ORDER BY user_id ASC")
                users = cursor.fetchall()
                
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
                
        except Exception as e:
            conn.rollback()
            QMessageBox.warning(self, "Ошибка SQL", f"Ошибка загрузки пользователей: {e}")
        finally:
            self.db.release_connection(conn)
            
        layout.addWidget(table)