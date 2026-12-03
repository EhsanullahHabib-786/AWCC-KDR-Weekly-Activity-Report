"""Full daily-activity entry: site search, activity, parts, description; plus the day's entries."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QCompleter, QDialog, QDialogButtonBox, QDoubleSpinBox,
                               QFormLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMessageBox,
                               QPushButton, QVBoxLayout, QWidget)

from app.config import (ACTIVITY_TYPES, CATEGORIES, CONDITIONS, DIRECTIONS, REGIONS)
from app.services import activities
from app.services.activities import fetch_rows, save_activity
from app.services.stock import InsufficientStock
from app.ui.common import fill, make_table, selected_id, warn


class PartDialog(QDialog):
    def __init__(self, conn, parent=None):
        super().__init__(parent)
        self.conn = conn
        self.setWindowTitle("Add part / item")
        form = QFormLayout(self)
        self.item = QComboBox()
        self.item.setEditable(False)
        new_btn = QPushButton("+ New item")
        row = QHBoxLayout()
        row.addWidget(self.item, 1)
        row.addWidget(new_btn)
        self.qty = QDoubleSpinBox()
        self.qty.setRange(0.01, 100000)
        self.qty.setValue(1)
        self.cond, self.direction, self.tag = QComboBox(), QComboBox(), QLineEdit()
        self.cond.addItems(CONDITIONS)
        self.direction.addItems(DIRECTIONS)
        self.tag.setPlaceholderText("battery tag / DG or engine serial (optional)")
        form.addRow("Item", row)
        form.addRow("Quantity", self.qty)
        form.addRow("Condition", self.cond)
        form.addRow("Direction", self.direction)
        form.addRow("Tag / serial", self.tag)
        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        form.addRow(box)
        new_btn.clicked.connect(self._new_item)
        self._load()

    def _load(self, select=None):
        self.item.clear()
        for r in self.conn.execute("SELECT id,name,unit FROM item_catalog ORDER BY name"):
            self.item.addItem(f"{r['name']} ({r['unit']})", r["id"])
        if select:
            self.item.setCurrentIndex(max(0, self.item.findData(select)))

    def _new_item(self):
        name, ok = QInputDialog.getText(self, "New item", "Item name:")
        if not ok or not name.strip():
            return
        unit, ok = QInputDialog.getText(self, "New item", "Unit (pcs, m, L, kg):", text="pcs")
        if not ok:
            return
        self.conn.execute("INSERT OR IGNORE INTO item_catalog(name,unit) VALUES (?,?)", (name.strip(), unit.strip() or "pcs"))
        self.conn.commit()
        new_id = self.conn.execute("SELECT id FROM item_catalog WHERE name=?", (name.strip(),)).fetchone()["id"]
        self._load(new_id)

    def value(self):
        return {"item_id": self.item.currentData(), "label": self.item.currentText(), "qty": self.qty.value(),
                "condition": self.cond.currentText(), "direction": self.direction.currentText(),
                "tag": self.tag.text().strip()}


class DailyTab(QWidget):
    saved = Signal()

    def __init__(self, conn, ctx):
        super().__init__()
        self.conn, self.ctx, self.parts = conn, ctx, []
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.site = QComboBox()
        self.site.setEditable(True)
        self.site.setInsertPolicy(QComboBox.NoInsert)
        comp = self.site.completer()
        comp.setFilterMode(Qt.MatchContains)
        comp.setCaseSensitivity(Qt.CaseInsensitive)
        self.dg = QComboBox()
        self.type, self.category, self.region = QComboBox(), QComboBox(), QComboBox()
        self.type.addItems(ACTIVITY_TYPES)
        self.category.addItems(CATEGORIES)
        for code, label in REGIONS:
            self.region.addItem(label, code)
        self.out = QCheckBox("Out of province duty (Day Shift only)")
        self.desc = QComboBox()
        self.desc.setEditable(True)
        self.desc.setInsertPolicy(QComboBox.NoInsert)
        self.hours = QDoubleSpinBox()
        self.hours.setRange(0, 100000)
        self.hours.setSpecialValueText("not recorded")
        self.save_tpl = QCheckBox("Save this description for reuse")
        form.addRow("Site (search by ID or name)", self.site)
        form.addRow("DG", self.dg)
        form.addRow("Activity type", self.type)
        form.addRow("Category", self.category)
        form.addRow("Region", self.region)
        form.addRow("", self.out)
        form.addRow("Description", self.desc)
        form.addRow("", self.save_tpl)
        form.addRow("DG running hours", self.hours)
        lay.addLayout(form)

        prow = QHBoxLayout()
        self.btn_part, self.btn_unpart = QPushButton("+ Add part / item"), QPushButton("Remove selected part")
        prow.addWidget(QLabel("Parts used (Installation):"))
        prow.addStretch(1)
        prow.addWidget(self.btn_part)
        prow.addWidget(self.btn_unpart)
        lay.addLayout(prow)
        self.parts_table = make_table(["Item", "Qty", "Condition", "Direction", "Tag / serial"])
        self.parts_table.setMaximumHeight(130)
        lay.addWidget(self.parts_table)

        self.btn_save = QPushButton("Save activity (keeps date / team / staff for the next site)")
        self.status = QLabel("")
        lay.addWidget(self.btn_save)
        lay.addWidget(self.status)
        lay.addWidget(QLabel("Entries for the selected date:"))
        self.day_table = make_table(["Site", "DG", "Type", "Team / Shift", "Description", "Performed by"])
        lay.addWidget(self.day_table)
        self.btn_delete = QPushButton("Delete selected entry")
        lay.addWidget(self.btn_delete)

        self.site.currentIndexChanged.connect(self._site_changed)
        self.btn_part.clicked.connect(self._add_part)
        self.btn_unpart.clicked.connect(self._remove_part)
        self.btn_save.clicked.connect(self._save)
        self.btn_delete.clicked.connect(self._delete)
        ctx.changed.connect(self.refresh_day)
        self.refresh()

    # ---- loading -------------------------------------------------------
    def refresh(self):
        current = self.site.currentData()
        self.site.blockSignals(True)
        self.site.clear()
        for s in self.conn.execute("SELECT id,site_code,name FROM sites WHERE is_active=1 ORDER BY site_code"):
            self.site.addItem(f"{s['site_code']} \u2014 {s['name']}", s["id"])
        self.site.setCurrentIndex(max(0, self.site.findData(current)) if current else -1)
        self.site.blockSignals(False)
        self.desc.clear()
        self.desc.addItem("")
        for t in self.conn.execute("SELECT text FROM description_templates ORDER BY text"):
            self.desc.addItem(t["text"])
        self.desc.setCurrentIndex(0)
        self._site_changed()
        self.refresh_day()

    def refresh_day(self):
        rows = fetch_rows(self.conn, self.ctx.iso, self.ctx.iso)
        fill(self.day_table, [[f"{r['site_code']} {r['site_name']}", r["capacity"], r["activity_type"],
                               f"Team {r['team_number']} / {r['shift']}", r["description"], r["performers"] or ""]
                              for r in rows], ids=[r["id"] for r in rows])

    def _site_changed(self, *_):
        site_id = self.site.currentData()
        self.dg.clear()
        if site_id is None:
            return
        for d in self.conn.execute("SELECT id,capacity_text FROM site_dgs WHERE site_id=? ORDER BY id", (site_id,)):
            self.dg.addItem(d["capacity_text"] or "DG", d["id"])
        s = self.conn.execute("SELECT region, province FROM sites WHERE id=?", (site_id,)).fetchone()
        if s["province"] != "BS":
            self.region.setCurrentIndex(max(0, self.region.findData(s["region"])))

    # ---- parts ---------------------------------------------------------
    def _add_part(self):
        dlg = PartDialog(self.conn, self)
        if dlg.exec():
            self.parts.append(dlg.value())
            self._show_parts()

    def _remove_part(self):
        row = self.parts_table.currentRow()
        if row >= 0:
            self.parts.pop(row)
            self._show_parts()

    def _show_parts(self):
        fill(self.parts_table, [[p["label"], f"{p['qty']:g}", p["condition"], p["direction"], p["tag"]]
                                for p in self.parts])

    # ---- save / delete ------------------------------------------------
    def _save(self):
        idx = self.site.findText(self.site.currentText())
        if idx < 0 or self.site.currentData() is None:
            warn(self, "Pick a site from the list (type part of its ID or name, then choose it).")
            return
        if not self.ctx.performers:
            warn(self, "Select the staff who did the work (top bar, 'Select staff').")
            return
        try:
            save_activity(
                self.conn, activity_date=self.ctx.iso, shift=self.ctx.shift, team_number=self.ctx.team,
                site_id=self.site.currentData(), dg_id=self.dg.currentData(), region=self.region.currentData(),
                activity_type=self.type.currentText(), category=self.category.currentText(),
                description=self.desc.currentText(), performers=self.ctx.performers,
                dg_hours=self.hours.value() or None, out_of_province=self.out.isChecked(),
                parts=self.parts, save_template=self.save_tpl.isChecked())
        except (ValueError, InsufficientStock) as e:
            warn(self, str(e))
            return
        self.status.setText(f"Saved for {self.site.currentText()} on {self.ctx.iso}.")
        self.parts = []
        self._show_parts()
        self.desc.setCurrentIndex(0)
        self.hours.setValue(0)
        self.saved.emit()

    def _delete(self):
        act_id = selected_id(self.day_table)
        if act_id is None:
            return
        if QMessageBox.question(self, "Delete entry", "Delete the selected entry?") != QMessageBox.Yes:
            return
        try:
            activities.delete_activity(self.conn, act_id)
        except InsufficientStock as e:
            warn(self, f"Cannot delete: {e}")
            return
        self.saved.emit()
