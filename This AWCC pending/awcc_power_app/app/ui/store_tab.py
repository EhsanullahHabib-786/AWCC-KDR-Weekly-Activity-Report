"""Used-parts store (dismantled / repaired stock) and a way to add manual stock or new catalog items."""
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from app.services import stock
from app.ui.common import fill, make_table, warn
from app.ui.daily_tab import PartDialog


class StoreTab(QWidget):
    def __init__(self, conn):
        super().__init__()
        self.conn = conn
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        self.btn_add = QPushButton("+ Add stock manually")
        top.addWidget(QLabel("Used parts available for re-installation"))
        top.addStretch(1)
        top.addWidget(self.btn_add)
        lay.addLayout(top)
        self.table = make_table(["Item", "Condition", "Quantity", "Unit"])
        lay.addWidget(self.table)
        self.btn_add.clicked.connect(self._add)
        self.refresh()

    def refresh(self):
        rows = self.conn.execute(
            "SELECT c.name, s.item_condition, s.qty, c.unit FROM used_parts_store s JOIN item_catalog c ON c.id=s.item_id "
            "WHERE s.qty > 0 ORDER BY c.name, s.item_condition").fetchall()
        fill(self.table, [[r["name"], r["item_condition"], f"{r['qty']:g}", r["unit"]] for r in rows])

    def _add(self):
        dlg = PartDialog(self.conn, self)
        if dlg.exec():
            v = dlg.value()
            try:
                with self.conn:
                    stock.add(self.conn, v["item_id"], v["condition"], v["qty"], None, "manual stock")
            except Exception as e:                     # noqa: BLE001 - show any DB problem to the user
                warn(self, str(e))
            self.refresh()
