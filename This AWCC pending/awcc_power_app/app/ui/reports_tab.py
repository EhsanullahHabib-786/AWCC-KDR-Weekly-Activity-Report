"""Weekly report: Start/End date pickers -> preview -> Word / Excel export (same rules for both)."""
from datetime import date, timedelta
from pathlib import Path

from PySide6.QtCore import QDate
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QCheckBox, QFileDialog, QHBoxLayout, QLabel, QMessageBox, QPlainTextEdit,
                               QPushButton, QVBoxLayout, QWidget)

from app.reports.data import build_report, fmt_date
from app.reports.weekly_docx import export_weekly_docx
from app.reports.weekly_xlsx import export_weekly_xlsx
from app.services.week_calendar import week_end, week_start
from app.ui.common import iso_qdate, make_date_edit, qdate_iso, warn


class ReportsTab(QWidget):
    def __init__(self, conn):
        super().__init__()
        self.conn = conn
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        ws = week_start(date.today())
        self.start = make_date_edit(QDate(ws.year, ws.month, ws.day))
        we = week_end(date.today())
        self.end = make_date_edit(QDate(we.year, we.month, we.day))
        self.btn_this, self.btn_prev = QPushButton("This week (Thu\u2013Wed)"), QPushButton("Previous week")
        for w in (QLabel("Start date:"), self.start, QLabel("End date:"), self.end, self.btn_this, self.btn_prev):
            top.addWidget(w)
        top.addStretch(1)
        lay.addLayout(top)
        self.parts = QCheckBox("Include consumed-parts summary (selected period and overall)")
        self.parts.setChecked(True)
        lay.addWidget(self.parts)
        self.btn_preview = QPushButton("Preview")
        lay.addWidget(self.btn_preview)
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        lay.addWidget(self.preview, 1)
        self.chart = QLabel()
        lay.addWidget(self.chart)
        bottom = QHBoxLayout()
        self.btn_word, self.btn_excel = QPushButton("Export Word (.docx)"), QPushButton("Export Excel (.xlsx)")
        bottom.addStretch(1)
        bottom.addWidget(self.btn_word)
        bottom.addWidget(self.btn_excel)
        lay.addLayout(bottom)
        self.btn_this.clicked.connect(lambda: self._set_week(0))
        self.btn_prev.clicked.connect(lambda: self._set_week(-7))
        self.btn_preview.clicked.connect(self.show_preview)
        self.btn_word.clicked.connect(lambda: self._export("docx"))
        self.btn_excel.clicked.connect(lambda: self._export("xlsx"))

    def _set_week(self, offset_days):
        ref = date.today() + timedelta(days=offset_days)
        s, e = week_start(ref), week_end(ref)
        self.start.setDate(QDate(s.year, s.month, s.day))
        self.end.setDate(QDate(e.year, e.month, e.day))

    def _range(self):
        return qdate_iso(self.start.date()), qdate_iso(self.end.date())

    def show_preview(self):
        start, end = self._range()
        try:
            rep = build_report(self.conn, start, end, self.parts.isChecked())
        except ValueError as e:
            warn(self, str(e))
            return
        lines = [rep["title"], f"Week ending / duration: {rep['duration']}", f"Prepared by: {rep['preparer']}", "",
                 "Top Accomplishments"] + [f"  {a}: {n}" for a, n in rep["accomplishments"]]
        lines += ["", f"Entries listed individually (A Services are counted only): {len(rep['listed_rows'])}",
                  "", "Summary Table", "  " + " | ".join(rep["summary_headers"])]
        lines += ["  " + " | ".join(str(x) for x in row) for row in rep["summary_rows"]]
        self.preview.setPlainText("\n".join(lines))
        pix = QPixmap()
        pix.loadFromData(rep["chart_png"])
        self.chart.setPixmap(pix.scaledToWidth(520))

    def _export(self, ext):
        start, end = self._range()
        if start > end:
            warn(self, "Start date must not be after End date.")
            return
        name = (f"Kandahar_power_weekly_Activity_report_as_of_{fmt_date(start)}_up_to_{fmt_date(end)}.{ext}")
        path, _ = QFileDialog.getSaveFileName(self, "Save weekly report",
                                              str(Path.home() / "Documents" / name), f"*.{ext}")
        if not path:
            return
        fn = export_weekly_docx if ext == "docx" else export_weekly_xlsx
        fn(self.conn, start, end, path, self.parts.isChecked())
        QMessageBox.information(self, "Saved", f"Saved:\n{path}")
