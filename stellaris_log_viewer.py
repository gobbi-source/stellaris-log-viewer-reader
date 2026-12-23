#!/usr/bin/env python3
"""Visualizzatore per error.log di Stellaris. Richiede: pip install PyQt6"""
import re
import sys
from collections import Counter
from pathlib import Path

from PyQt6.QtCore import QAbstractTableModel, QStandardPaths, Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QFileDialog, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QMainWindow, QPlainTextEdit, QPushButton, QSplitter, QTableView,
    QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

ERR, WARN = "Errori", "Warning"
ProgramName = "Stellaris log viewer"
version = "1.0.0"
LOG_FILE = "stellaris_log_viewer.log"
if getattr(sys, 'frozen', False):
    # Se è un eseguibile compilato (.exe)
    CURRENT_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    # Se è un normale script python (.py)
    CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
# (gruppo, nome, regex). Vince la prima che corrisponde.
RULES = [
    (ERR,  "Struttura rotta (key={)", r'Expected format is "key=\{"'),
    (ERR,  "Chiave di struttura duplicata", r"key: (category|modifier|potential|ai_weight|prerequisites) already exists"),
    (WARN, "supported_version non valida", r"Invalid supported_version"),
    (WARN, "File della mod mancanti", r"Could not find files for mod"),
    (WARN, "Animazioni mancanti", r"(Failed to find|Could not find) animation"),
    (WARN, "Locator mancanti", r"is missing (required )?locator"),
    (WARN, "Oggetto già esistente", r"already exists"),
    (WARN, "Localizzazione mancante", r"Missing \w+ localization"),
    (ERR,  "Token inatteso", r"Unexpected token"),
    (ERR,  "Comando MTTH sconosciuto", r"unknown command"),
    (ERR,  "Riferimento tecnologia non valido", r"Invalid technology|invalid technology|deferred read key reference tech_"),
    (ERR,  "Altri riferimenti non validi", r"deferred read key reference"),
    (ERR,  "Componenti / slot nave", r"component (slot|template)"),
    (ERR,  "Sezioni nave", r"[Ss]ection template"),
    (ERR,  "CSV non letto", r"Failed to parse .*\.csv"),
    (ERR,  "inline_script sconosciuto", r"Unknown inline_script"),
]
OTHER = (ERR, "Altro")

ENTRY = re.compile(r"^\[(\d\d:\d\d:\d\d)\]\[([^\]]+)\]: ?(.*)")
FILE = re.compile(r'((?:common|events|gfx|interface|map|mod)/[\w./-]+?\.\w+)')
LINE = re.compile(r"(?:near line|line)\s*:?\s*(\d+)")
NEAR = 40  # righe di distanza per considerare un errore vicino a una rottura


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
        e["group"], e["cat"] = next(((g, n) for g, n, rx in RULES if re.search(rx, t)), OTHER)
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
        if e["cat"] == "Struttura rotta (key={)":
            m = re.search(r"\(no BOM\): (\w+), near line", e["text"])
            key = m[1] if m else None
        else:
            m = re.search(r'Unknown component template "(\w+)"', e["text"])
            if m:
                key = m[1]
            else:
                continue
        e["link"] = "CAUSA PROBABILE"
        roots.append((e["file"], e["line"], key))
        if key:
            lost.add(key)
    lost_rx = re.compile(r"\b(" + "|".join(map(re.escape, lost)) + r")\b") if lost else None
    for e in entries:
        if e["link"]:
            continue
        broken_loc = re.search(r"localization: (category|modifier|potential|ai_weight)", e["text"])
        if (lost_rx and lost_rx.search(e["text"])) or (roots and broken_loc):
            e["link"] = "conseguenza"
        elif e["line"] and any(f and e["file"] == f and n and abs(e["line"] - n) <= NEAR
                               for f, n, _ in roots):
            e["link"] = "vicino alla causa"
    return roots


class Model(QAbstractTableModel):
    HEAD = ["Ora", "Categoria", "Cascata", "File", "Riga", "Messaggio"]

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
            return self.HEAD[i]

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        e = self.rows[index.row()]
        if role == Qt.ItemDataRole.DisplayRole:
            return [e["time"], e["cat"], e["link"], e["file"], e["line"],
                    e["text"].split("\n")[0]][index.column()]
        if role == Qt.ItemDataRole.ForegroundRole and index.column() in (1, 2):
            return QColor("#d9534f" if e["group"] == ERR else "#c98a00")


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Stellaris error.log")
        self.resize(1300, 750)
        self.setAcceptDrops(True)
        self.entries, self.path = [], None

        open_btn, reload_btn = QPushButton("Apri…"), QPushButton("Ricarica")
        open_btn.clicked.connect(self.choose)
        reload_btn.clicked.connect(lambda: self.path and self.load(self.path))
        self.search = QLineEdit(placeholderText="Cerca nel testo…")
        self.search.textChanged.connect(self.refresh)
        self.hide_cascade = QCheckBox("Nascondi conseguenze")
        self.hide_cascade.toggled.connect(self.refresh)
        top = QHBoxLayout()
        for w in (open_btn, reload_btn, self.search, self.hide_cascade):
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

    def choose(self):
        docs = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
        start = Path(docs) / "Paradox Interactive/Stellaris/logs"
        name, _ = QFileDialog.getOpenFileName(self, "Apri error.log", str(start), "Log (*.log *.txt);;Tutti (*)")
        if name:
            self.load(name)

    def load(self, path):
        try:
            text = Path(path).read_text(encoding="utf-8-sig", errors="replace")
        except OSError as exc:
            self.statusBar().showMessage(f"Impossibile leggere il file: {exc}")
            return
        # al ricaricamento conserva le spunte scelte
        old = {}
        for g in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(g)
            for i in range(top.childCount()):
                item = top.child(i)
                old[item.data(0, Qt.ItemDataRole.UserRole)] = item.checkState(0)
        self.path = path
        self.entries = parse(text)
        roots = find_cascades(self.entries)

        counts = Counter((e["group"], e["cat"]) for e in self.entries)
        self.tree.blockSignals(True)
        self.tree.clear()
        for group in (ERR, WARN):
            total = sum(n for (g, _), n in counts.items() if g == group)
            top = QTreeWidgetItem(self.tree, [f"{group} ({total})"])
            top.setFlags(top.flags() | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsAutoTristate)
            for (g, name), n in sorted(counts.items()):
                if g != group:
                    continue
                item = QTreeWidgetItem(top, [f"{name} ({n})"])
                item.setData(0, Qt.ItemDataRole.UserRole, name)
                default = Qt.CheckState.Checked if g == ERR else Qt.CheckState.Unchecked
                item.setCheckState(0, old.get(name, default))
            top.setExpanded(True)
        self.tree.blockSignals(False)

        if roots:
            items = []
            for f, n, k in roots:
                where = f" (riga {n})" if n else ""
                items.append(f"• {f}{where}: {k or 'chiave sconosciuta'} probabilmente non caricata")
            self.banner.setText(
                "⚠ Trovate rotture di lettura: è probabile che molti altri errori siano "
                "conseguenze. Correggi prima queste, poi rigenera il log.\n" + "\n".join(items))
        self.banner.setVisible(bool(roots))
        self.detail.clear()
        self.refresh()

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
                and not (self.hide_cascade.isChecked() and e["link"] == "conseguenza")]
        self.model.set_rows(rows)
        self.statusBar().showMessage(f"{len(rows)} di {len(self.entries)} voci — {self.path or ''}")

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        self.load(event.mimeData().urls()[0].toLocalFile())


if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = Window()
    win.show()
    if len(sys.argv) > 1:
        win.load(sys.argv[1])
    sys.exit(app.exec())
