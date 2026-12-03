"""Site search engine: any site by name or ID + from/to date -> full history, exportable."""
from pathlib import Path

from PySide6.QtCore import QDate
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
                               QVBoxLayout, QWidget)

from app.reports.data import fmt_date
from app.reports.site_report import export_site_history
from app.services.search import site_history
from app.ui.common import fill, make_date_edit, make_table, qdate_iso, warn


class SearchTab(QWidget):
    def __init__(self, conn):
        super().__init__()
        self.conn = conn
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        self.query = QLineEdit()
        self.query.setPlaceholderText("Site name or ID (e.g. Zorshar or KDR-100)")
        self.start = make_date_edit(QDate.currentDate().addDays(-30))
        self.end = make_date_edit()
        self.btn_search = QPushButton("Search")
        for w in (self.query, QLabel("From:"), self.start, QLabel("To:"), self.end, self.btn_search):
            top.addWidget(w, 1 if w is self.query else 0)
        lay.addLayout(top)
        self.count = QLabel("")
        lay.addWidget(self.count)
        self.table = make_table(["Date", "Site ID", "Site", "DG", "Activity Type", "Team / Shift", "Description",
                                 "Performed by", "Parts"])
        lay.addWidget(self.table)
        bottom = QHBoxLayout()
        self.btn_word, self.btn_excel = QPushButton("Export Word (.docx)"), QPushButton("Export Excel (.xlsx)")
        bottom.addStretch(1)
        bottom.addWidget(self.btn_word)
        bottom.addWidget(self.btn_excel)
        lay.addLayout(bottom)
        self.btn_search.clicked.connect(self.run)
        self.query.returnPressed.connect(self.run)
        self.btn_word.clicked.connect(lambda: self._export("docx"))
        self.btn_excel.clicked.connect(lambda: self._export("xlsx"))

    def _range(self):
        return qdate_iso(self.start.date()), qdate_iso(self.end.date())

    def run(self):
        if not self.query.text().strip():
            warn(self, "Type a site name or ID.")
            return
        start, end = self._range()
        rows = site_history(self.conn, self.query.text(), start, end)
        fill(self.table, [[fmt_date(r["activity_date"]), r["site_code"], r["site_name"], r["capacity"],
                           r["activity_type"], f"Team {r['team_number']} / {r['shift']}", r["description"],
                           r["performers"] or "", r["parts"]] for r in rows])
        self.count.setText(f"{len(rows)} entries, oldest first.")

    def _export(self, ext):
        start, end = self._range()
        if start > end:
            warn(self, "Start date must not be after End date.")
            return
        safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in self.query.text().strip()) or "site"
        default = str(Path.home() / "Documents" / f"Site_history_{safe}_{start}_to_{end}.{ext}")
        path, _ = QFileDialog.getSaveFileName(self, "Save site history", default, f"*.{ext}")
        if not path:
            return
        export_site_history(self.conn, self.query.text(), start, end, path)
        QMessageBox.information(self, "Saved", f"Saved:\n{path}")
