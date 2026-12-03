"""Main window: header (logo + preparer), shared context bar, tabs, File menu."""
import shutil
from datetime import date

from PySide6.QtCore import QDate, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
                               QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox, QPlainTextEdit,
                               QTabWidget, QVBoxLayout, QWidget)

from app.config import APP_NAME, DEFAULT_PREPARER
from app.db.connection import backup_to, get_setting, set_setting
from app.db.seed_import import import_sites
from app.paths import db_path, logo_path
from app.ui.common import Context, ContextBar, iso_qdate, make_date_edit, qdate_iso, warn
from app.ui.daily_tab import DailyTab
from app.ui.notes_tab import NotesTab
from app.ui.province_tab import ProvinceTab
from app.ui.reports_tab import ReportsTab
from app.ui.search_tab import SearchTab
from app.ui.staff_tab import StaffTab
from app.ui.store_tab import StoreTab


class SettingsDialog(QDialog):
    def __init__(self, conn, parent=None):
        super().__init__(parent)
        self.conn = conn
        self.setWindowTitle("Settings")
        form = QFormLayout(self)
        self.preparer = QLineEdit(get_setting(conn, "preparer", DEFAULT_PREPARER))
        self.ramadan = QCheckBox("Ramadan period (three shifts per day)")
        rs, re_ = get_setting(conn, "ramadan_start"), get_setting(conn, "ramadan_end")
        self.rstart = make_date_edit(iso_qdate(rs) if rs else QDate.currentDate())
        self.rend = make_date_edit(iso_qdate(re_) if re_ else QDate.currentDate())
        self.ramadan.setChecked(bool(rs and re_))
        self.holidays = QPlainTextEdit()
        self.holidays.setPlaceholderText("Official holidays (Eid etc.), one date per line: YYYY-MM-DD")
        self.holidays.setPlainText("\n".join(r["day"] for r in conn.execute("SELECT day FROM calendar_days ORDER BY day")))
        form.addRow("Report prepared by", self.preparer)
        form.addRow(self.ramadan)
        form.addRow("Ramadan starts", self.rstart)
        form.addRow("Ramadan ends", self.rend)
        form.addRow("Official holidays", self.holidays)
        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.accepted.connect(self._save)
        box.rejected.connect(self.reject)
        form.addRow(box)

    def _save(self):
        days = [d.strip() for d in self.holidays.toPlainText().splitlines() if d.strip()]
        bad = [d for d in days if not QDate.fromString(d, "yyyy-MM-dd").isValid()]
        if bad:
            warn(self, f"Not a valid date (use YYYY-MM-DD): {bad[0]}")
            return
        set_setting(self.conn, "preparer", self.preparer.text().strip() or DEFAULT_PREPARER)
        set_setting(self.conn, "ramadan_start", qdate_iso(self.rstart.date()) if self.ramadan.isChecked() else "")
        set_setting(self.conn, "ramadan_end", qdate_iso(self.rend.date()) if self.ramadan.isChecked() else "")
        with self.conn:
            self.conn.execute("DELETE FROM calendar_days")
            self.conn.executemany("INSERT OR IGNORE INTO calendar_days(day) VALUES (?)", [(d,) for d in days])
        self.accept()


class MainWindow(QMainWindow):
    def __init__(self, conn):
        super().__init__()
        self.conn = conn
        self.setWindowTitle(APP_NAME)
        self.ctx = Context(conn)
        central = QWidget()
        lay = QVBoxLayout(central)
        header = QHBoxLayout()
        logo = QLabel()
        path = logo_path()
        if path:
            pix = QPixmap(str(path))
            logo.setPixmap(pix.scaledToHeight(52, Qt.SmoothTransformation))
        self.preparer = QLabel()
        header.addWidget(logo)
        header.addStretch(1)
        header.addWidget(self.preparer)
        lay.addLayout(header)
        lay.addWidget(ContextBar(self.ctx))

        self.tabs = QTabWidget()
        self.daily = DailyTab(conn, self.ctx)
        self.kdr = ProvinceTab(conn, self.ctx, None, "KDR")          # Kandahar + Spinboldak: sees every site
        self.zbl = ProvinceTab(conn, self.ctx, "ZBL", "ZBL")
        self.uzn = ProvinceTab(conn, self.ctx, "UZN", "UZN")
        self.hld = ProvinceTab(conn, self.ctx, "HLD", "HLD")
        self.staff, self.store = StaffTab(conn, self.ctx), StoreTab(conn)
        self.search, self.reports, self.notes = SearchTab(conn), ReportsTab(conn), NotesTab(conn)
        for widget, title in ((self.daily, "Daily Activity"), (self.kdr, "Kandahar + Spinboldak"),
                              (self.zbl, "Zabul"), (self.uzn, "Rozgan"), (self.hld, "Helmand"),
                              (self.staff, "Staff"), (self.store, "Used-Parts Store"),
                              (self.search, "Site Search"), (self.reports, "Weekly Report"),
                              (self.notes, "Report Notes")):
            self.tabs.addTab(widget, title)
        lay.addWidget(self.tabs, 1)
        self.setCentralWidget(central)

        for t in (self.daily, self.kdr, self.zbl, self.uzn, self.hld):
            t.saved.connect(self.refresh_all)

        menu = self.menuBar().addMenu("&File")
        for text, fn in (("Backup database…", self.backup), ("Restore database…", self.restore),
                         ("Import sites from Word…", self.import_word), ("Settings…", self.settings),
                         ("Exit", self.close)):
            menu.addAction(text, fn)
        self._update_header()

    def _update_header(self):
        self.preparer.setText(get_setting(self.conn, "preparer", DEFAULT_PREPARER))

    def refresh_all(self):
        for t in (self.daily, self.kdr, self.zbl, self.uzn, self.hld, self.store, self.staff):
            t.refresh()

    # ---- menu actions --------------------------------------------------
    def backup(self):
        default = f"awcc_power_backup_{date.today():%Y%m%d}.db"
        path, _ = QFileDialog.getSaveFileName(self, "Backup database", default, "*.db")
        if path:
            backup_to(self.conn, path)
            QMessageBox.information(self, "Backup", f"Backup saved:\n{path}")

    def restore(self):
        path, _ = QFileDialog.getOpenFileName(self, "Restore database", "", "*.db")
        if not path:
            return
        ok = QMessageBox.question(self, "Restore",
                                  "This replaces ALL current data with the backup file. Continue?") == QMessageBox.Yes
        if not ok:
            return
        self.conn.close()
        shutil.copy2(path, db_path())
        QMessageBox.information(self, "Restore", "Database restored. The app will now close - please open it again.")
        QApplication.instance().quit()

    def import_word(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import sites from Word", "", "*.docx")
        if not path:
            return
        try:
            counts, log = import_sites(self.conn, path)
        except Exception as e:                                   # noqa: BLE001 - show the problem to the user
            warn(self, f"Could not read the Word file:\n{e}")
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Import review log")
        dlg.resize(700, 500)
        v = QVBoxLayout(dlg)
        summary = (f"New sites: {counts['sites']}   DGs added: {counts['dgs']}   Duplicates removed: "
                   f"{counts['duplicates_removed']}   Descriptions saved: {counts['templates']}   Skipped rows: {counts['skipped']}")
        v.addWidget(QLabel(summary))
        text = QPlainTextEdit("\n".join(log) or "No warnings.")
        text.setReadOnly(True)
        v.addWidget(text)
        box = QDialogButtonBox(QDialogButtonBox.Ok)
        box.accepted.connect(dlg.accept)
        v.addWidget(box)
        dlg.exec()
        self.refresh_all()

    def settings(self):
        if SettingsDialog(self.conn, self).exec():
            self._update_header()
            self.ctx.changed.emit()
