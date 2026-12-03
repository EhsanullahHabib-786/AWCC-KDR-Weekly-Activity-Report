"""One section per location. Kandahar + Spinboldak show every site; the others show their own prefix
(plus Brand Shops / remote sectors, which appear in every tab)."""
from collections import defaultdict

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QHBoxLayout, QInputDialog, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget)

from app.services.activities import save_activity
from app.services.service_rules import evaluate
from app.services.stock import InsufficientStock
from app.ui.common import AddSiteDialog, fill, make_table, selected_id, warn

LEVEL_COLOURS = {1: "#FFF2CC", 2: "#F8CBAD", 3: "#E7E6E6"}


class ProvinceTab(QWidget):
    saved = Signal()

    def __init__(self, conn, ctx, prefix, default_region):
        super().__init__()
        self.conn, self.ctx, self.prefix, self.default_region = conn, ctx, prefix, default_region
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("Filter by site ID or name…")
        self.btn_check = QPushButton("\u2714  Checked")
        self.btn_service = QPushButton("A Service")
        self.btn_add = QPushButton("+ Add New Site")
        for w in (self.filter, self.btn_check, self.btn_service, self.btn_add):
            top.addWidget(w, 1 if w is self.filter else 0)
        lay.addLayout(top)
        self.table = make_table(["Site ID", "Site Name", "Region", "DG Capacity", "Last A Service",
                                 "Last Checkup", "Status"])
        lay.addWidget(self.table)
        self.note = QLabel("Select a site, choose date / shift / team / staff in the top bar, then click Checked or A Service.")
        lay.addWidget(self.note)
        self.filter.textChanged.connect(self.refresh)
        self.btn_check.clicked.connect(lambda: self.record("Checkup", "Checked"))
        self.btn_service.clicked.connect(lambda: self.record("A Service", "A service"))
        self.btn_add.clicked.connect(self.add_site)
        self.refresh()

    def refresh(self):
        text = self.filter.text().strip()
        where, args = "s.is_active=1", []
        if self.prefix:
            where += " AND (s.province=? OR s.province='BS')"
            args.append(self.prefix)
        if text:
            where += " AND (s.site_code LIKE ? OR s.name LIKE ?)"
            args += [f"%{text}%", f"%{text}%"]
        sites = self.conn.execute(
            f"SELECT s.id, s.site_code, s.name, s.region FROM sites s WHERE {where} ORDER BY s.site_code", args).fetchall()
        dgs = defaultdict(list)
        for d in self.conn.execute("SELECT * FROM site_dgs"):
            dgs[d["site_id"]].append(d)
        rows, levels = [], []
        for s in sites:
            ds = dgs[s["id"]]
            evals = [evaluate(d["last_service_date"], d["last_checkup_date"], d["last_hours"]) for d in ds] or [(3, "No DG")]
            worst = max(evals, key=lambda e: e[0])
            rows.append([s["site_code"], s["name"], s["region"], " + ".join(d["capacity_text"] for d in ds),
                         max((d["last_service_date"] or "" for d in ds), default=""),
                         max((d["last_checkup_date"] or "" for d in ds), default=""), worst[1]])
            levels.append(worst[0])
        fill(self.table, rows, ids=[s["id"] for s in sites])
        for r, level in enumerate(levels):
            if level in LEVEL_COLOURS:
                self.table.item(r, 6).setBackground(QColor(LEVEL_COLOURS[level]))

    def add_site(self):
        if AddSiteDialog(self.conn, self, self.default_region).exec():
            self.saved.emit()

    def record(self, activity_type, description):
        site_id = selected_id(self.table)
        if site_id is None:
            warn(self, "Select a site first.")
            return
        if not self.ctx.performers:
            warn(self, "Select the staff who did the work (top bar, 'Select staff').")
            return
        dgs = self.conn.execute("SELECT id, capacity_text FROM site_dgs WHERE site_id=? ORDER BY id", (site_id,)).fetchall()
        dg_id = dgs[0]["id"] if len(dgs) == 1 else None
        if len(dgs) > 1:
            labels = [f"{i + 1}. {d['capacity_text'] or 'DG'}" for i, d in enumerate(dgs)]
            choice, ok = QInputDialog.getItem(self, "Which DG?", "DG:", labels, 0, False)
            if not ok:
                return
            dg_id = dgs[labels.index(choice)]["id"]
        site = self.conn.execute("SELECT region, province FROM sites WHERE id=?", (site_id,)).fetchone()
        region = self.default_region if site["province"] == "BS" else site["region"]
        try:
            save_activity(self.conn, activity_date=self.ctx.iso, shift=self.ctx.shift, team_number=self.ctx.team,
                          site_id=site_id, dg_id=dg_id, region=region, activity_type=activity_type,
                          category="Mechanical", description=description, performers=self.ctx.performers)
        except (ValueError, InsufficientStock) as e:
            warn(self, str(e))
            return
        self.note.setText(f"Saved: {activity_type} on {self.ctx.iso} (team {self.ctx.team}, {self.ctx.shift}).")
        self.saved.emit()
