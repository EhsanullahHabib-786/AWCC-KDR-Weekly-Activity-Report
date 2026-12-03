"""Report notes: Top Issues, Completed CRQs, Key Targets and Ongoing power projects (typed by the user)."""
from PySide6.QtCore import QDate
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLineEdit,
                               QMessageBox, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget)

from app.config import SECTIONS
from app.ui.common import fill, make_date_edit, make_table, qdate_iso, selected_id, warn


class EntryDialog(QDialog):
    def __init__(self, section, parent=None):
        super().__init__(parent)
        self.section = section
        self.setWindowTitle(f"Add - {SECTIONS[section]}")
        self.resize(480, 260)
        form = QFormLayout(self)
        self.date = make_date_edit()
        if section == "project":
            self.c1, self.c2, self.c3 = QLineEdit(), QLineEdit(), QLineEdit()
            form.addRow("System Role", self.c1)
            form.addRow("Progress", self.c2)
            form.addRow("Owner", self.c3)
        else:
            self.c1 = QPlainTextEdit()
            form.addRow("Date", self.date)
            form.addRow("Text", self.c1)
        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        form.addRow(box)

    def value(self):
        text = lambda w: w.toPlainText().strip() if isinstance(w, QPlainTextEdit) else w.text().strip()
        if self.section == "project":
            return qdate_iso(QDate.currentDate()), text(self.c1), text(self.c2), text(self.c3)
        return qdate_iso(self.date.date()), text(self.c1), "", ""


class NotesTab(QWidget):
    def __init__(self, conn):
        super().__init__()
        self.conn = conn
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        self.section = QComboBox()
        for key, label in SECTIONS.items():
            self.section.addItem(label, key)
        self.btn_add, self.btn_del = QPushButton("+ Add"), QPushButton("Delete selected")
        top.addWidget(self.section, 1)
        top.addWidget(self.btn_add)
        top.addWidget(self.btn_del)
        lay.addLayout(top)
        self.table = make_table(["Date", "Text"])
        lay.addWidget(self.table)
        self.section.currentIndexChanged.connect(self.refresh)
        self.btn_add.clicked.connect(self._add)
        self.btn_del.clicked.connect(self._delete)
        self.refresh()

    def refresh(self):
        key = self.section.currentData()
        rows = self.conn.execute("SELECT * FROM report_entries WHERE section=? AND is_active=1 ORDER BY entry_date, id",
                                 (key,)).fetchall()
        if key == "project":
            self.table.setColumnCount(3)
            self.table.setHorizontalHeaderLabels(["System Role", "Progress", "Owner"])
            fill(self.table, [[r["col1"], r["col2"], r["col3"]] for r in rows], ids=[r["id"] for r in rows])
        else:
            self.table.setColumnCount(2)
            self.table.setHorizontalHeaderLabels(["Date", "Text"])
            fill(self.table, [[r["entry_date"], r["col1"]] for r in rows], ids=[r["id"] for r in rows])

    def _add(self):
        key = self.section.currentData()
        dlg = EntryDialog(key, self)
        if not dlg.exec():
            return
        d, c1, c2, c3 = dlg.value()
        if not c1:
            warn(self, "The text is empty.")
            return
        self.conn.execute("INSERT INTO report_entries(section,entry_date,col1,col2,col3) VALUES (?,?,?,?,?)",
                          (key, d, c1, c2, c3))
        self.conn.commit()
        self.refresh()

    def _delete(self):
        entry = selected_id(self.table)
        if entry is None:
            return
        if QMessageBox.question(self, "Delete", "Delete the selected entry?") == QMessageBox.Yes:
            self.conn.execute("DELETE FROM report_entries WHERE id=?", (entry,))
            self.conn.commit()
            self.refresh()
