"""Shared widgets: shared 'current entry' context bar, staff picker, add-site dialog, table helpers."""
from PySide6.QtCore import QDate, QObject, Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDateEdit, QDialog, QDialogButtonBox, QFormLayout,
                               QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QMessageBox, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout)

from app.config import PROVINCES, REGIONS, ROLES
from app.db.seed_import import PREFIX_RE, REGION_BY_PREFIX, province_of
from app.services.sites import add_site
from app.services.week_calendar import day_name, day_type, shifts_for


def qdate_iso(qd: QDate) -> str:
    return qd.toString("yyyy-MM-dd")


def iso_qdate(text: str) -> QDate:
    return QDate.fromString(text, "yyyy-MM-dd")


def make_date_edit(qdate=None) -> QDateEdit:
    w = QDateEdit(qdate or QDate.currentDate())
    w.setCalendarPopup(True)
    w.setDisplayFormat("dd-MMM-yyyy")
    return w


def make_table(headers) -> QTableWidget:
    t = QTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setSelectionMode(QAbstractItemView.SingleSelection)
    t.setAlternatingRowColors(True)
    t.horizontalHeader().setStretchLastSection(True)
    return t


def fill(table, rows, ids=None):
    table.setRowCount(0)
    for i, row in enumerate(rows):
        table.insertRow(i)
        for c, value in enumerate(row):
            item = QTableWidgetItem("" if value is None else str(value))
            if c == 0 and ids is not None:
                item.setData(Qt.UserRole, ids[i])
            table.setItem(i, c, item)
    table.resizeColumnsToContents()


def selected_id(table):
    row = table.currentRow()
    item = table.item(row, 0) if row >= 0 else None
    return item.data(Qt.UserRole) if item else None


def warn(parent, text, title="Please check"):
    QMessageBox.warning(parent, title, text)


class Context(QObject):
    """The 'current entry' shared by every tab: date, shift, team and the selected staff."""
    changed = Signal()

    def __init__(self, conn):
        super().__init__()
        self.conn = conn
        self.date = QDate.currentDate()
        self.shift = "Day"
        self.team = 1
        self.performers = []

    @property
    def iso(self) -> str:
        return qdate_iso(self.date)


class StaffPicker(QDialog):
    def __init__(self, conn, selected_ids, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Select staff")
        self.resize(420, 520)
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search name…")
        self.role = QComboBox()
        self.role.addItems(["All roles"] + ROLES)
        top.addWidget(self.search, 1)
        top.addWidget(self.role)
        lay.addLayout(top)
        self.list = QListWidget()
        lay.addWidget(self.list)
        for e in conn.execute("SELECT id,name,role FROM employees WHERE is_active=1 ORDER BY role,name"):
            item = QListWidgetItem(f"{e['name']}  \u2014  {e['role']}")
            item.setData(Qt.UserRole, e["id"])
            item.setData(Qt.UserRole + 1, (e["name"].lower(), e["role"]))
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked if e["id"] in selected_ids else Qt.Unchecked)
            self.list.addItem(item)
        self.search.textChanged.connect(self._filter)
        self.role.currentTextChanged.connect(self._filter)
        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        lay.addWidget(box)

    def _filter(self):
        text, role = self.search.text().lower().strip(), self.role.currentText()
        for i in range(self.list.count()):
            item = self.list.item(i)
            name, r = item.data(Qt.UserRole + 1)
            item.setHidden(not ((not text or text in name) and (role == "All roles" or role == r)))

    def selected(self):
        return [self.list.item(i).data(Qt.UserRole) for i in range(self.list.count())
                if self.list.item(i).checkState() == Qt.Checked]


class ContextBar(QFrame):
    """Date / shift / team / staff - applies to every entry made in the app."""

    def __init__(self, ctx: Context):
        super().__init__()
        self.ctx = ctx
        self.setFrameShape(QFrame.StyledPanel)
        lay = QHBoxLayout(self)
        self.date = make_date_edit(ctx.date)
        self.info = QLabel()
        self.shift = QComboBox()
        self.team = QSpinBox()
        self.team.setRange(1, 8)
        self.staff_btn = QPushButton()
        for w in (QLabel("Date:"), self.date, self.info, QLabel("Shift:"), self.shift,
                  QLabel("Team:"), self.team, self.staff_btn):
            lay.addWidget(w)
        lay.addStretch(1)
        self.date.dateChanged.connect(self._date_changed)
        self.shift.currentTextChanged.connect(self._shift_changed)
        self.team.valueChanged.connect(self._team_changed)
        self.staff_btn.clicked.connect(self._pick_staff)
        self._date_changed(ctx.date)
        self._update_staff_label()

    def _date_changed(self, qd):
        self.ctx.date = qd
        kind = day_type(self.ctx.conn, self.ctx.iso)
        self.info.setText(f"{day_name(self.ctx.iso)} \u2013 {kind}")
        shifts, current = shifts_for(kind), self.ctx.shift
        self.shift.blockSignals(True)
        self.shift.clear()
        self.shift.addItems(shifts)
        self.shift.setCurrentText(current if current in shifts else shifts[0])
        self.shift.blockSignals(False)
        self.ctx.shift = self.shift.currentText()
        self.ctx.changed.emit()

    def _shift_changed(self, text):
        if text:
            self.ctx.shift = text
            self.ctx.changed.emit()

    def _team_changed(self, value):
        self.ctx.team = value
        self.ctx.changed.emit()

    def _update_staff_label(self):
        self.staff_btn.setText(f"Select staff ({len(self.ctx.performers)})")

    def _pick_staff(self):
        dlg = StaffPicker(self.ctx.conn, self.ctx.performers, self)
        if dlg.exec():
            self.ctx.performers = dlg.selected()
            self._update_staff_label()
            self.ctx.changed.emit()


class AddSiteDialog(QDialog):
    def __init__(self, conn, parent=None, default_region="KDR"):
        super().__init__(parent)
        self.conn = conn
        self.setWindowTitle("Add New Site")
        form = QFormLayout(self)
        self.code, self.name, self.caps = QLineEdit(), QLineEdit(), QLineEdit()
        self.caps.setPlaceholderText("e.g. 13.5, 22  (one value per DG)")
        self.province, self.region = QComboBox(), QComboBox()
        self.province.addItems(PROVINCES)
        for code, label in REGIONS:
            self.region.addItem(label, code)
        self.region.setCurrentIndex(max(0, self.region.findData(default_region)))
        form.addRow("Site ID", self.code)
        form.addRow("Site name", self.name)
        form.addRow("Province prefix", self.province)
        form.addRow("Region", self.region)
        form.addRow("DG capacities (kVA)", self.caps)
        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.accepted.connect(self._ok)
        box.rejected.connect(self.reject)
        form.addRow(box)
        self.code.textChanged.connect(self._guess)

    def _guess(self, text):
        if PREFIX_RE.match(text):
            self.province.setCurrentText(province_of(text.strip().upper()))
            region = REGION_BY_PREFIX.get(PREFIX_RE.match(text).group(1).upper(), "KDR")
            self.region.setCurrentIndex(max(0, self.region.findData(region)))

    def _ok(self):
        try:
            add_site(self.conn, self.code.text(), self.name.text(), self.province.currentText(),
                     self.region.currentData(), self.caps.text().split(","))
        except ValueError as e:
            warn(self, str(e))
            return
        self.accept()
