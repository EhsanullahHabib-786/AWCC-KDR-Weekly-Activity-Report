"""Unified staff directory (no employee IDs): search, filter by role, add new hire, deactivate."""
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout,
                               QLineEdit, QPushButton, QVBoxLayout, QWidget)

from app.config import ROLES
from app.ui.common import fill, make_table, selected_id, warn


class AddHireDialog(QDialog):
    def __init__(self, conn, parent=None):
        super().__init__(parent)
        self.conn = conn
        self.setWindowTitle("Add New Hire")
        form = QFormLayout(self)
        self.name, self.role, self.note = QLineEdit(), QComboBox(), QLineEdit()
        self.role.addItems(ROLES)
        self.note.setPlaceholderText("optional - tells two people with the same name apart")
        form.addRow("Name", self.name)
        form.addRow("Role", self.role)
        form.addRow("Note", self.note)
        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.accepted.connect(self._ok)
        box.rejected.connect(self.reject)
        form.addRow(box)

    def _ok(self):
        name = self.name.text().strip()
        if not name:
            warn(self, "Enter the employee's name.")
            return
        self.conn.execute("INSERT INTO employees(name,role,note) VALUES (?,?,?)",
                          (name, self.role.currentText(), self.note.text().strip()))
        self.conn.commit()
        self.accept()


class StaffTab(QWidget):
    def __init__(self, conn, ctx):
        super().__init__()
        self.conn, self.ctx = conn, ctx
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search name…")
        self.role = QComboBox()
        self.role.addItems(["All roles"] + ROLES)
        self.show_inactive = QCheckBox("Show inactive")
        self.btn_add, self.btn_toggle = QPushButton("+ Add New Hire"), QPushButton("Remove / Restore selected")
        for w in (self.search, self.role, self.show_inactive, self.btn_add, self.btn_toggle):
            top.addWidget(w, 1 if w is self.search else 0)
        lay.addLayout(top)
        self.table = make_table(["Name", "Role", "Note", "Status"])
        lay.addWidget(self.table)
        self.search.textChanged.connect(self.refresh)
        self.role.currentTextChanged.connect(self.refresh)
        self.show_inactive.toggled.connect(self.refresh)
        self.btn_add.clicked.connect(self._add)
        self.btn_toggle.clicked.connect(self._toggle)
        self.refresh()

    def refresh(self):
        q, args = "SELECT id,name,role,note,is_active FROM employees WHERE 1=1", []
        if not self.show_inactive.isChecked():
            q += " AND is_active=1"
        if self.search.text().strip():
            q += " AND name LIKE ?"
            args.append(f"%{self.search.text().strip()}%")
        if self.role.currentText() != "All roles":
            q += " AND role=?"
            args.append(self.role.currentText())
        rows = self.conn.execute(q + " ORDER BY role, name", args).fetchall()
        fill(self.table, [[r["name"], r["role"], r["note"], "Active" if r["is_active"] else "Removed"] for r in rows],
             ids=[r["id"] for r in rows])

    def _add(self):
        if AddHireDialog(self.conn, self).exec():
            self.refresh()

    def _toggle(self):
        emp = selected_id(self.table)
        if emp is None:
            return
        self.conn.execute("UPDATE employees SET is_active = 1 - is_active WHERE id=?", (emp,))
        self.conn.commit()
        self.ctx.performers = [p for p in self.ctx.performers if p != emp]
        self.refresh()
