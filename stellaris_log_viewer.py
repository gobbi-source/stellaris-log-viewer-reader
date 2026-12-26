#!/usr/bin/env python3
"""Visualizzatore per error.log di Stellaris. Richiede: pip install PyQt6"""
import json
import logging
import os
import re
import sys
from collections import Counter
from pathlib import Path

from PyQt6.QtCore import QAbstractTableModel, QLocale, QPointF, QRectF, QStandardPaths, Qt
from PyQt6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QMainWindow, QMessageBox, QPlainTextEdit, QPushButton,
    QSplitter, QTableView, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

ERR, WARN = "errors", "warnings"
ProgramName = "Stellaris log viewer"
version = "1.0.0"
LOG_FILE = "stellaris_log_viewer.log"

# cartella dello script (o dell'eseguibile, se impacchettato)
if getattr(sys, 'frozen', False):
    CURRENT_DIR = Path(os.path.dirname(os.path.abspath(sys.executable)))
else:
    CURRENT_DIR = Path(os.path.dirname(os.path.abspath(__file__)))
TRANSLATIONS_FILE = Path(__file__).resolve().parent / "translations.json"

log = logging.getLogger(ProgramName)
TEXTS, language = {}, "en"


def setup_logging():
    """Scrive su file solo quando c'è qualcosa da registrare (delay=True)."""
    try:
        handler = logging.FileHandler(CURRENT_DIR / LOG_FILE, encoding="utf-8", delay=True)
    except OSError:
        handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter(
        f"%(asctime)s %(levelname)s v{version}: %(message)s"))
    log.addHandler(handler)
    sys.excepthook = handle_crash


def handle_crash(exc_type, exc, tb):
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc, tb)
        return
    log.critical("Errore non gestito / Unhandled error", exc_info=(exc_type, exc, tb))
    sys.__excepthook__(exc_type, exc, tb)
    # un solo avviso aperto alla volta, anche se l'errore si ripete
    if QApplication.instance() and not getattr(handle_crash, "showing", False):
        handle_crash.showing = True
        QMessageBox.critical(None, ProgramName,
                             f"{tr('crash')}\n{CURRENT_DIR / LOG_FILE}\n\n{exc_type.__name__}: {exc}")
        handle_crash.showing = False


def load_translations():
    try:
        TEXTS.update(json.loads(TRANSLATIONS_FILE.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        log.exception("Impossibile leggere / Cannot read %s", TRANSLATIONS_FILE)


def tr(key, **values):
    """Testo nella lingua corrente; ripiega sull'inglese, poi sulla chiave."""
    text = TEXTS.get(language, {}).get(key) or TEXTS.get("en", {}).get(key, key)
    return text.format(**values) if values else text


def system_language():
    code = QLocale.system().name().split("_")[0]
    return code if code in TEXTS else "en"


def make_icon():
    """Foglio di appunti con un occhio che lo scansiona (disegnato su 64x64)."""
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        pix = QPixmap(size, size)
        pix.fill(Qt.GlobalColor.transparent)
        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.scale(size / 64, size / 64)
        # foglio
        p.setPen(QPen(QColor("#5f6b73"), 3))
        p.setBrush(QColor("#ffffff"))
        p.drawRoundedRect(QRectF(5, 5, 44, 55), 4, 4)
        p.fillRect(QRectF(7, 7, 40, 9), QColor("#8bc34a"))
        p.setPen(QPen(QColor("#90a4ae"), 3))
        for y, end in ((23, 41), (30, 35), (37, 27)):
            p.drawLine(QPointF(12, y), QPointF(end, y))
        # raggio di scansione
        p.fillRect(QRectF(9, 43, 36, 4), QColor(76, 175, 80, 130))
        # occhio
        eye = QPainterPath(QPointF(20, 45))
        eye.quadTo(QPointF(41, 21), QPointF(62, 45))
        eye.quadTo(QPointF(41, 69), QPointF(20, 45))
        p.setPen(QPen(QColor("#263238"), 3.5))
        p.setBrush(QColor("#ffffff"))
        p.drawPath(eye)
        p.setPen(Qt.PenStyle.NoPen)
        for radius, color, dx, dy in ((9, "#1e88e5", 0, 0), (4.5, "#102027", 0, 0), (2, "#ffffff", 3, -3)):
            p.setBrush(QColor(color))
            p.drawEllipse(QPointF(41 + dx, 45 + dy), radius, radius)
        p.end()
        icon.addPixmap(pix)
    return icon

MACRORULES = [
    (WARN, "dlc", r"^dlc\.cpp"),
]
# (gruppo, nome, regex). Vince la prima che corrisponde.
RULES = [
    (ERR,  "broken_structure", r'Expected format is "key=\{"'),
    (ERR,  "duplicate_key", r"key: (category|modifier|potential|ai_weight|prerequisites) already exists"),
    (WARN, "supported_version", r"Invalid supported_version"),
    (WARN, "missing_mod_files", r"Could not find files for mod"),
    (WARN, "missing_animation", r"(Failed to find|Could not find) animation"),
    (WARN, "missing_locator", r"is missing (required )?locator"),
    (WARN, "already_exists", r"already exists"),
    (WARN, "missing_localization", r"Missing \w+ localization"),
    (ERR,  "not_found_starbase_buildable", r"Failed to find starbase buildable"),
    (ERR,  "Missing_localization_key", r"Missing localization key"),
    
    (ERR,  "unexpected_token", r"Unexpected token"),
    (ERR,  "unknown_mtth", r"unknown command"),
    (ERR,  "invalid_tech", r"Invalid technology|invalid technology|deferred read key reference tech_"),
    (ERR,  "invalid_reference", r"deferred read key reference"),
    (ERR,  "ship_component", r"component (slot|template)"),
    (ERR,  "ship_section", r"[Ss]ection template"),
    (ERR,  "csv_failed", r"Failed to parse .*\.csv"),
    (ERR,  "unknown_inline", r"Unknown inline_script"),
]
OTHER = (ERR, "other")

ENTRY = re.compile(r"^\[(\d\d:\d\d:\d\d)\]\[([^\]]+)\]: ?(.*)")
FILE = re.compile(r'((?:common|events|gfx|interface|map|mod)/[\w./-]+?\.\w+)')
LINE = re.compile(r"(?:near line|line)\s*:?\s*(\d+)")
NEAR = 40  # righe di distanza per considerare un errore vicino a una rottura

def classify(src, text):
    for group, name, rx in RULES:
        if re.search(rx, text):
            return group, name
    for group, name, rx in MACRORULES:
        if re.search(rx, src):
            return group, name
    return OTHER
def parse(text):
    entries = []
    for raw in text.splitlines():
        m = ENTRY.match(raw)
        if m:
            entries.append({"time": m[1], "src": m[2], "text": m[3]})
        elif entries:
            entries[-1]["text"] += "\n" + raw
    for e in entries:
        t = e["text"]
        e["group"], e["cat"] = classify(e["src"], t)
        f = FILE.search(t)
        lines = LINE.findall(t)
        e["file"] = f[1] if f else ""
        e["line"] = int(lines[-1]) if lines else None
        e["link"] = ""
    return entries


def find_cascades(entries):
    """Segna cause probabili, errori vicini e conseguenze. Restituisce le cause."""
    roots, lost = [], set()
    for e in entries:
        key = None
        if e["cat"] == "broken_structure":
            m = re.search(r"\(no BOM\): (\w+), near line", e["text"])
            key = m[1] if m else None
        else:
            m = re.search(r'Unknown component template "(\w+)"', e["text"])
            if m:
                key = m[1]
            else:
                continue
        e["link"] = "root"
        roots.append((e["file"], e["line"], key))
        if key:
            lost.add(key)
    lost_rx = re.compile(r"\b(" + "|".join(map(re.escape, lost)) + r")\b") if lost else None
    for e in entries:
        if e["link"]:
            continue
        broken_loc = re.search(r"localization: (category|modifier|potential|ai_weight)", e["text"])
        if (lost_rx and lost_rx.search(e["text"])) or (roots and broken_loc):
            e["link"] = "consequence"
        elif e["line"] and any(f and e["file"] == f and n and abs(e["line"] - n) <= NEAR
                               for f, n, _ in roots):
            e["link"] = "near"
    return roots


class Model(QAbstractTableModel):
    HEAD = ["col_time", "col_category", "col_cascade", "col_file", "col_line", "col_message"]

    def __init__(self):
        super().__init__()
        self.rows = []

    def set_rows(self, rows):
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()

    def rowCount(self, parent=None):
        return len(self.rows)

    def columnCount(self, parent=None):
        return len(self.HEAD)

    def headerData(self, i, orient, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole and orient == Qt.Orientation.Horizontal:
            return tr(self.HEAD[i])

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        e = self.rows[index.row()]
        if role == Qt.ItemDataRole.DisplayRole:
            link = tr("link_" + e["link"]) if e["link"] else ""
            return [e["time"], tr("cat_" + e["cat"]), link, e["file"], e["line"],
                    e["text"].split("\n")[0]][index.column()]
        if role == Qt.ItemDataRole.ForegroundRole and index.column() in (1, 2):
            return QColor("#d9534f" if e["group"] == ERR else "#c98a00")


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Stellaris error.log")
        self.resize(1300, 750)
        self.setAcceptDrops(True)
        self.entries, self.roots, self.path = [], [], None

        self.open_btn, self.reload_btn = QPushButton(), QPushButton()
        self.open_btn.clicked.connect(self.choose)
        self.reload_btn.clicked.connect(lambda: self.path and self.load(self.path))
        self.search = QLineEdit()
        self.search.textChanged.connect(self.refresh)
        self.hide_cascade = QCheckBox()
        self.hide_cascade.toggled.connect(self.refresh)
        top = QHBoxLayout()
        self.language_label, self.language_box = QLabel(), QComboBox()
        for code, texts in TEXTS.items():
            self.language_box.addItem(texts.get("language_name", code), code)
        self.language_box.setCurrentIndex(self.language_box.findData(language))
        self.language_box.currentIndexChanged.connect(self.change_language)
        for w in (self.open_btn, self.reload_btn, self.search, self.hide_cascade,
                  self.language_label, self.language_box):
            top.addWidget(w)

        self.banner = QLabel(wordWrap=True)
        self.banner.setStyleSheet("background:#fff3cd;color:#5c4400;padding:8px;")
        self.banner.hide()

        self.tree = QTreeWidget(headerHidden=True)
        self.tree.itemChanged.connect(self.refresh)
        self.model = Model()
        self.table = QTableView()
        self.table.setModel(self.model)
        self.table.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.table.horizontalHeader().setStretchLastSection(True)
        for i, width in enumerate((70, 210, 130, 300, 55)):
            self.table.setColumnWidth(i, width)
        self.detail = QPlainTextEdit(readOnly=True)
        self.table.selectionModel().currentRowChanged.connect(
            lambda cur, _: cur.isValid() and self.detail.setPlainText(self.model.rows[cur.row()]["text"]))

        right = QSplitter(Qt.Orientation.Vertical)
        right.addWidget(self.table)
        right.addWidget(self.detail)
        right.setSizes([550, 150])
        split = QSplitter()
        split.addWidget(self.tree)
        split.addWidget(right)
        split.setSizes([300, 1000])

        box = QWidget()
        layout = QVBoxLayout(box)
        layout.addLayout(top)
        layout.addWidget(self.banner)
        layout.addWidget(split, 1)
        self.setCentralWidget(box)
        self.statusBar().addPermanentWidget(QLabel(f"v{version}"))  # in basso a destra
        self.retranslate()

    def change_language(self):
        global language
        language = self.language_box.currentData()
        self.retranslate()

    def retranslate(self):
        self.open_btn.setText(tr("open"))
        self.reload_btn.setText(tr("reload"))
        self.search.setPlaceholderText(tr("search"))
        self.hide_cascade.setText(tr("hide_consequences"))
        self.language_label.setText(tr("language"))
        self.model.headerDataChanged.emit(Qt.Orientation.Horizontal, 0, len(self.model.HEAD) - 1)
        if self.path:
            self.fill_tree()
            self.update_banner()
            self.refresh()

    def choose(self):
        docs = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
        start = Path(docs) / "Paradox Interactive/Stellaris/logs"
        name, _ = QFileDialog.getOpenFileName(
            self, tr("open_title"), str(start), f"Log (*.log *.txt);;{tr('all_files')} (*)")
        if name:
            self.load(name)

    def load(self, path):
        try:
            text = Path(path).read_text(encoding="utf-8-sig", errors="replace")
        except OSError as exc:
            log.error("Lettura fallita / Read failed: %s", exc)
            self.statusBar().showMessage(tr("read_error", error=exc))
            return
        self.path = path
        self.entries = parse(text)
        self.roots = find_cascades(self.entries)
        self.fill_tree()
        self.update_banner()
        self.detail.clear()
        self.refresh()

    def fill_tree(self):
        # al ricaricamento conserva le spunte scelte
        old = {}
        for g in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(g)
            for i in range(top.childCount()):
                item = top.child(i)
                old[item.data(0, Qt.ItemDataRole.UserRole)] = item.checkState(0)
        counts = Counter((e["group"], e["cat"]) for e in self.entries)
        self.tree.blockSignals(True)
        self.tree.clear()
        for group in (ERR, WARN):
            total = sum(n for (g, _), n in counts.items() if g == group)
            top = QTreeWidgetItem(self.tree, [f"{tr(group)} ({total})"])
            top.setFlags(top.flags() | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsAutoTristate)
            for (g, name), n in sorted(counts.items()):
                if g != group:
                    continue
                item = QTreeWidgetItem(top, [f"{tr('cat_' + name)} ({n})"])
                item.setData(0, Qt.ItemDataRole.UserRole, name)
                default = Qt.CheckState.Checked if g == ERR else Qt.CheckState.Unchecked
                item.setCheckState(0, old.get(name, default))
            top.setExpanded(True)
        self.tree.blockSignals(False)

    def update_banner(self):
        if self.roots:
            items = []
            for f, n, k in self.roots:
                where = f" ({tr('line')} {n})" if n else ""
                items.append(f"• {f}{where}: {k or tr('unknown_key')} {tr('not_loaded')}")
            self.banner.setText(tr("banner") + "\n" + "\n".join(items))
        self.banner.setVisible(bool(self.roots))

    def refresh(self, *_):
        active = set()
        for g in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(g)
            for i in range(top.childCount()):
                item = top.child(i)
                if item.checkState(0) == Qt.CheckState.Checked:
                    active.add(item.data(0, Qt.ItemDataRole.UserRole))
        query = self.search.text().lower()
        rows = [e for e in self.entries
                if e["cat"] in active and query in e["text"].lower()
                and not (self.hide_cascade.isChecked() and e["link"] == "consequence")]
        self.model.set_rows(rows)
        self.statusBar().showMessage(tr("status", shown=len(rows), total=len(self.entries), path=self.path or ""))

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        self.load(event.mimeData().urls()[0].toLocalFile())


def main():
    global language
    setup_logging()
    try:
        if sys.platform == "win32":  # icona corretta anche nella barra delle applicazioni
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("StellarisLogViewer")
        app = QApplication(sys.argv)
        app.setApplicationName(ProgramName)
        app.setWindowIcon(make_icon())
        load_translations()
        language = system_language()
        win = Window()
        win.show()
        if len(sys.argv) > 1:
            win.load(sys.argv[1])
        return app.exec()
    except Exception:
        handle_crash(*sys.exc_info())
        return 1


if __name__ == "__main__":
    sys.exit(main())