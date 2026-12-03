"""AWCC KDR Power Department app - entry point."""
import sys
import traceback


def main() -> int:
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QApplication, QMessageBox

    from app.config import BODY_PT, FONT_NAME
    from app.db.connection import connect
    from app.ui.main_window import MainWindow

    app = QApplication(sys.argv)
    app.setFont(QFont(FONT_NAME, BODY_PT))
    app.setStyleSheet("QTabBar::tab { font-size: 14pt; padding: 6px 14px; }")

    def show_error(exc_type, exc, tb):
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        QMessageBox.critical(None, "Unexpected error", text[-1500:])

    sys.excepthook = show_error
    conn = connect()
    window = MainWindow(conn)
    window.showMaximized()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
