"""Desktop application (Linux and macOS): sheet editor, LaTeX view/editor, PDF preview."""
from __future__ import annotations

import os
import sys
import tempfile
import uuid
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, QTimer, Signal, QUrl
from PySide6.QtGui import QAction, QIcon, QColor, QPalette, QDesktopServices, QFont, QKeySequence
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout, QFrame,
    QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMainWindow, QMenu, QMessageBox,
    QPlainTextEdit, QPushButton, QScrollArea, QSpinBox, QSplitter, QTableWidget,
    QTableWidgetItem, QTabWidget, QToolBar, QToolButton, QVBoxLayout, QWidget,
)

from . import __version__
from .colors import parse_color
from .glass import IS_MAC, apply_native_glass, stylesheet
from .latex import DEFAULT_SETTINGS, LatexError, compile_pdf, find_pdflatex, tex_from_grid
from .profile import SheetError, example_grid
from .workbook import SAVE_FORMATS, Sheet, Workbook, load, save

try:
    from PySide6.QtPdf import QPdfDocument
    from PySide6.QtPdfWidgets import QPdfView
except ImportError:  # pragma: no cover
    QPdfDocument = QPdfView = None

DEFAULT_ROWS, DEFAULT_COLS = 40, 12
OPEN_FILTER = "Spreadsheets (*.xlsx *.xlsm *.ods *.numbers *.csv);;All files (*)"


def _fmt(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float):
        return f"{round(v, 10):g}" if abs(v) < 1e15 else str(v)
    return str(v)


# ----------------------------------------------------------------------------- build worker
class _Signals(QObject):
    done = Signal(str, str)          # job id, pdf path
    failed = Signal(str, str, str)   # job id, message, log


class BuildJob(QRunnable):
    def __init__(self, job_id: str, tex: str, out: str):
        super().__init__()
        self.job_id, self.tex, self.out = job_id, tex, out
        self.signals = _Signals()

    def run(self):
        try:
            compile_pdf(self.tex, self.out)
            result = (self.signals.done, (self.job_id, self.out))
        except LatexError as exc:
            result = (self.signals.failed, (self.job_id, str(exc), exc.log))
        except Exception as exc:  # noqa: BLE001
            result = (self.signals.failed, (self.job_id, str(exc), ""))
        try:
            result[0].emit(*result[1])
        except RuntimeError:      # the window was closed while the build was running
            pass


# ----------------------------------------------------------------------------- sheet table
class SheetTable(QTableWidget):
    edited = Signal()

    def __init__(self, sheet: Sheet):
        rows = max(DEFAULT_ROWS, len(sheet.grid) + 10)
        cols = max(DEFAULT_COLS, max((len(r) for r in sheet.grid), default=0) + 4)
        super().__init__(rows, cols)
        self.sheet = sheet
        self._loading = True
        for r, row in enumerate(sheet.grid):
            for c, v in enumerate(row):
                if v is not None and str(v) != "":
                    self.setItem(r, c, QTableWidgetItem(_fmt(v)))
        self._loading = False
        self._letters()
        self.setAlternatingRowColors(False)
        self.horizontalHeader().setDefaultSectionSize(92)
        self.verticalHeader().setDefaultSectionSize(26)
        self.itemChanged.connect(self._changed)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._menu)
        self._refresh_colors()

    # data <-> grid
    def grid(self) -> list[list]:
        last_r, last_c = -1, -1
        for r in range(self.rowCount()):
            for c in range(self.columnCount()):
                it = self.item(r, c)
                if it and it.text().strip():
                    last_r, last_c = max(last_r, r), max(last_c, c)
        out = []
        for r in range(last_r + 1):
            row = []
            for c in range(last_c + 1):
                it = self.item(r, c)
                row.append(it.text().strip() if it and it.text().strip() else None)
            out.append(row)
        return out

    def _changed(self, item):
        if self._loading:
            return
        self.sheet.grid = self.grid()
        if item.row() == 0:
            self._refresh_colors()
        self._grow()
        self.edited.emit()

    def _letters(self):
        def name(c):
            out = ""
            c += 1
            while c:
                c, rem = divmod(c - 1, 26)
                out = chr(65 + rem) + out
            return out
        self.setHorizontalHeaderLabels([name(c) for c in range(self.columnCount())])

    def setColumnCount(self, n):
        super().setColumnCount(n)
        self._letters()

    def insertColumn(self, c):
        super().insertColumn(c)
        self._letters()

    def removeColumn(self, c):
        super().removeColumn(c)
        self._letters()

    def _grow(self):
        g = self.sheet.grid
        if len(g) + 5 > self.rowCount():
            self.setRowCount(len(g) + 20)
        width = max((len(r) for r in g), default=0)
        if width + 3 > self.columnCount():
            self.setColumnCount(width + 6)

    def _refresh_colors(self):
        self._loading = True
        for c in range(0, self.columnCount(), 2):
            it = self.item(0, c)
            if not it:
                continue
            try:
                r, g, b = parse_color(it.text())
                it.setBackground(QColor(r, g, b))
                it.setForeground(QColor("white" if (0.299 * r + 0.587 * g + 0.114 * b) < 150 else "black"))
                it.setToolTip(f"path colour RGB {r},{g},{b}")
            except ValueError:
                it.setBackground(QColor(0, 0, 0, 0))
                it.setForeground(QColor("#c00000") if it.text().strip() else QColor("black"))
                it.setToolTip("unknown colour: use a name (blue), 'R,G,B' or #rrggbb")
            f = it.font()
            f.setBold(True)
            it.setFont(f)
        self._loading = False

    # clipboard and keys
    def keyPressEvent(self, ev):
        if ev.matches(QKeySequence.Paste):
            self.paste()
        elif ev.matches(QKeySequence.Copy):
            self.copy()
        elif ev.key() in (Qt.Key_Delete, Qt.Key_Backspace) and self.state() != QTableWidget.EditingState:
            self.clear_selection()
        else:
            super().keyPressEvent(ev)

    def copy(self):
        ranges = self.selectedRanges()
        if not ranges:
            return
        rg = ranges[0]
        lines = []
        for r in range(rg.topRow(), rg.bottomRow() + 1):
            cells = []
            for c in range(rg.leftColumn(), rg.rightColumn() + 1):
                it = self.item(r, c)
                cells.append(it.text() if it else "")
            lines.append("\t".join(cells))
        QApplication.clipboard().setText("\n".join(lines))

    def paste(self):
        text = QApplication.clipboard().text()
        if not text:
            return
        r0, c0 = max(self.currentRow(), 0), max(self.currentColumn(), 0)
        rows = text.rstrip("\n").split("\n")
        self._loading = True
        for i, line in enumerate(rows):
            for j, val in enumerate(line.rstrip("\r").split("\t")):
                r, c = r0 + i, c0 + j
                if r >= self.rowCount():
                    self.setRowCount(r + 10)
                if c >= self.columnCount():
                    self.setColumnCount(c + 4)
                self.setItem(r, c, QTableWidgetItem(val.strip()))
        self._loading = False
        self.sheet.grid = self.grid()
        self._refresh_colors()
        self.edited.emit()

    def clear_selection(self):
        self._loading = True
        for it in self.selectedItems():
            it.setText("")
        self._loading = False
        self.sheet.grid = self.grid()
        self._refresh_colors()
        self.edited.emit()

    def _menu(self, pos):
        m = QMenu(self)
        m.addAction("Insert row above", lambda: self._insert_row(self.currentRow()))
        m.addAction("Insert row below", lambda: self._insert_row(self.currentRow() + 1))
        m.addAction("Delete row", lambda: self._remove(rows=True))
        m.addSeparator()
        m.addAction("Insert path (2 columns) left", lambda: self._insert_path(self.currentColumn()))
        m.addAction("Delete column", lambda: self._remove(rows=False))
        m.addSeparator()
        m.addAction("Copy", self.copy)
        m.addAction("Paste", self.paste)
        m.addAction("Clear", self.clear_selection)
        m.exec(self.viewport().mapToGlobal(pos))

    def _insert_row(self, r):
        self.insertRow(max(r, 0))
        self.sheet.grid = self.grid()
        self.edited.emit()

    def _insert_path(self, c):
        c = max(c, 0) - (max(c, 0) % 2)
        self.insertColumn(c)
        self.insertColumn(c)
        self.sheet.grid = self.grid()
        self._refresh_colors()
        self.edited.emit()

    def _remove(self, rows: bool):
        if rows:
            self.removeRow(self.currentRow())
        else:
            self.removeColumn(self.currentColumn())
        self.sheet.grid = self.grid()
        self._refresh_colors()
        self.edited.emit()


# ----------------------------------------------------------------------------- settings panel
class SettingsPanel(QWidget):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.sheet: Sheet | None = None
        form = QFormLayout(self)
        form.setLabelAlignment(Qt.AlignRight)
        self.w = {}

        def dbl(key, lo, hi, step, suffix=""):
            sp = QDoubleSpinBox()
            sp.setRange(lo, hi)
            sp.setSingleStep(step)
            sp.setDecimals(2)
            sp.setSuffix(suffix)
            sp.valueChanged.connect(lambda v, k=key: self._set(k, v))
            self.w[key] = sp
            return sp

        form.addRow("Width", dbl("width_cm", 5, 100, 1, " cm"))
        form.addRow("Height", dbl("height_cm", 3, 100, 1, " cm"))
        for key, lab in (("ymin", "y min"), ("ymax", "y max")):
            row = QHBoxLayout()
            auto = QCheckBox("auto")
            sp = QDoubleSpinBox()
            sp.setRange(-1000, 1000)
            sp.setDecimals(1)
            auto.toggled.connect(lambda on, k=key, s=sp: (s.setEnabled(not on),
                                                         self._set(k, None if on else s.value())))
            sp.valueChanged.connect(lambda v, k=key, a=auto: None if a.isChecked() else self._set(k, v))
            row.addWidget(auto)
            row.addWidget(sp)
            self.w[key] = (auto, sp)
            box = QWidget()
            box.setLayout(row)
            row.setContentsMargins(0, 0, 0, 0)
            form.addRow(lab, box)
        tick = dbl("ytick_step", 0, 500, 1)
        tick.setSpecialValueText("auto")
        form.addRow("y tick step", tick)
        dec = QSpinBox()
        dec.setRange(0, 3)
        dec.valueChanged.connect(lambda v: self._set("decimals", v))
        self.w["decimals"] = dec
        form.addRow("Decimals", dec)
        fs = QComboBox()
        fs.addItems(["10", "11", "12"])
        fs.currentTextChanged.connect(lambda t: self._set("font_pt", int(t)))
        self.w["font_pt"] = fs
        form.addRow("Font size (pt)", fs)
        form.addRow("Bar length", dbl("bar_fraction", 0.1, 0.9, 0.05, " × step"))
        form.addRow("Bar width", dbl("bar_width_pt", 0.5, 10, 0.5, " pt"))
        form.addRow("Connector width", dbl("connector_width_pt", 0.2, 6, 0.2, " pt"))
        cs = QComboBox()
        cs.addItems(["dashed", "densely dashed", "dotted", "densely dotted", "solid"])
        cs.currentTextChanged.connect(lambda t: self._set("connector_style", t))
        self.w["connector_style"] = cs
        form.addRow("Connector style", cs)
        lc = QComboBox()
        lc.addItems(["black", "path"])
        lc.currentTextChanged.connect(lambda t: self._set("label_color", t))
        self.w["label_color"] = lc
        form.addRow("Label colour", lc)
        for key, lab in (("merge_shared", "Merge identical levels"), ("show_reference_value", "Value at merged start"),
                         ("end_dots", "Dots at bar ends"), ("legend", "Legend (path names)")):
            cb = QCheckBox(lab)
            cb.toggled.connect(lambda on, k=key: self._set(k, on))
            self.w[key] = cb
            form.addRow("", cb)
        sc = QLineEdit()
        sc.editingFinished.connect(lambda: self._set("shared_color", sc.text().strip() or "black"))
        self.w["shared_color"] = sc
        form.addRow("Merged level colour", sc)
        yl = QLineEdit()
        yl.editingFinished.connect(lambda: self._set("ylabel", yl.text()))
        self.w["ylabel"] = yl
        form.addRow("y label (LaTeX)", yl)
        ar = QPlainTextEdit()
        ar.setPlaceholderText("auto\nINT1 - TS2\npath 1: RC - PC left")
        ar.setToolTip(
            "Vertical ΔG‡/ΔG arrows, one per line:\n"
            "  auto              largest barrier of every path\n"
            "  auto <path>       largest barrier of one path (name or number)\n"
            "  A - B             between two points (labels; spaces around '-', or '->')\n"
            "  <path>: A - B     when labels are not unique\n"
            "  … left / right    optional side of the arrow")
        ar.setFixedHeight(70)
        ar.textChanged.connect(lambda: self._set("arrows", ar.toPlainText().strip()))
        self.w["arrows"] = ar
        form.addRow("ΔG‡ arrows", ar)
        reset = QPushButton("Reset to defaults")
        reset.clicked.connect(self._reset)
        form.addRow("", reset)
        self._loading = False

    def _set(self, key, value):
        if self._loading or self.sheet is None:
            return
        if value == DEFAULT_SETTINGS.get(key) or (key == "ytick_step" and value == 0):
            self.sheet.settings.pop(key, None)
        else:
            self.sheet.settings[key] = value
        self.changed.emit()

    def _reset(self):
        if self.sheet is not None:
            self.sheet.settings.clear()
            self.load(self.sheet)
            self.changed.emit()

    def load(self, sheet: Sheet):
        self.sheet = sheet
        st = {**DEFAULT_SETTINGS, **sheet.settings}
        self._loading = True
        for key, w in self.w.items():
            v = st.get(key)
            if isinstance(w, tuple):
                auto, sp = w
                auto.setChecked(v is None)
                sp.setEnabled(v is not None)
                if v is not None:
                    sp.setValue(v)
            elif isinstance(w, QDoubleSpinBox):
                w.setValue(v or 0)
            elif isinstance(w, QSpinBox):
                w.setValue(int(v))
            elif isinstance(w, QComboBox):
                w.setCurrentText(str(v))
            elif isinstance(w, QCheckBox):
                w.setChecked(bool(v))
            elif isinstance(w, QPlainTextEdit):
                if w.toPlainText() != (v or ""):
                    w.setPlainText(v or "")
            elif isinstance(w, QLineEdit):
                w.setText(str(v))
        self._loading = False


# ----------------------------------------------------------------------------- main window
def _card(widget: QWidget, margins=8) -> QFrame:
    f = QFrame()
    f.setObjectName("card")
    lay = QVBoxLayout(f)
    lay.setContentsMargins(margins, margins, margins, margins)
    lay.addWidget(widget)
    return f


class MainWindow(QMainWindow):
    def __init__(self, path: str | None = None):
        super().__init__()
        self.book = Workbook()
        self.path: Path | None = None
        self.dirty = False
        self.tmpdir = Path(tempfile.mkdtemp(prefix="gibbsapp-preview-"))
        self.pool = QThreadPool.globalInstance()
        self.current_job = None
        self.last_pdf: dict[str, str] = {}
        self._updating_tex = False

        self.setWindowTitle("Gibbs Profile")
        self.resize(1440, 860)
        self.setUnifiedTitleAndToolBarOnMac(True)
        self._build_toolbar()

        central = QWidget()
        central.setObjectName("central")
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(10, 4, 10, 4)
        split = QSplitter(Qt.Horizontal)
        outer.addWidget(split)

        # left: sheets
        self.tabs = QTabWidget()
        self.tabs.setTabPosition(QTabWidget.South)
        self.tabs.setMovable(True)
        self.tabs.setDocumentMode(True)
        self.tabs.currentChanged.connect(self._sheet_switched)
        self.tabs.tabBarDoubleClicked.connect(self.rename_sheet)
        self.tabs.tabBar().setContextMenuPolicy(Qt.CustomContextMenu)
        self.tabs.tabBar().customContextMenuRequested.connect(self._tab_menu)
        self.tabs.tabBar().tabMoved.connect(self._tab_moved)
        add_btn = QToolButton()
        add_btn.setText("+")
        add_btn.setToolTip("Add sheet")
        add_btn.clicked.connect(self.add_sheet)
        self.tabs.setCornerWidget(add_btn, Qt.BottomRightCorner)
        hint = QLabel("Row 1: path colour (blue, 0,115,153 or #0073aa) | path name.  Below: label | ΔG (kcal/mol), "
                      "one row per step.  Labels like TS1_2 become <b>TS1</b>₂; LaTeX is allowed.")
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#6e6e73; padding:2px 4px;")
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.addWidget(hint)
        ll.addWidget(self.tabs)
        split.addWidget(_card(left))

        # right: preview / latex / settings
        self.side = QTabWidget()
        self.side.setDocumentMode(True)
        self.preview = self._make_preview()
        self.side.addTab(self.preview, "Preview")
        self.side.addTab(self._make_latex_panel(), "LaTeX")
        self.settings = SettingsPanel()
        self.settings.changed.connect(self._sheet_edited)
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setWidget(self.settings)
        sa.setStyleSheet("QScrollArea{background:transparent;border:none;} QScrollArea>QWidget>QWidget{background:transparent;}")
        self.side.addTab(sa, "Settings")
        split.addWidget(_card(self.side))
        split.setSizes([640, 800])

        self.statusBar().showMessage("Ready")
        self.auto_timer = QTimer(self, singleShot=True, interval=900, timeout=self.build)
        self.tex_timer = QTimer(self, singleShot=True, interval=250, timeout=self.refresh_tex)

        if path:
            self.open_path(path)
        else:
            self.new_workbook(example=True)
        if not find_pdflatex():
            QTimer.singleShot(300, lambda: QMessageBox.warning(
                self, "pdflatex not found",
                "No LaTeX installation was found. Install MacTeX (macOS) or TeX Live (Linux) "
                "with pgfplots and mhchem; the LaTeX code can still be viewed and exported."))

    # ---- UI construction
    def _build_toolbar(self):
        tb = QToolBar("Main")
        tb.setMovable(False)
        tb.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.addToolBar(tb)

        def act(text, slot, shortcut=None, tip=None):
            a = QAction(text, self)
            a.triggered.connect(slot)
            if shortcut:
                a.setShortcut(shortcut)
            a.setToolTip(tip or text)
            tb.addAction(a)
            return a

        act("New", lambda: self.new_workbook(), QKeySequence.New)
        act("Open…", self.open_dialog, QKeySequence.Open)
        act("Save", self.save, QKeySequence.Save)
        act("Save As…", self.save_as, QKeySequence.SaveAs)
        tb.addSeparator()
        act("Add Sheet", self.add_sheet, "Ctrl+T")
        tb.addSeparator()
        self.build_action = act("Build PDF", self.build, "Ctrl+B", "Compile the LaTeX of this sheet to PDF")
        tb.widgetForAction(self.build_action).setObjectName("primary")
        self.auto_action = QAction("Auto-build", self, checkable=True, checked=True)
        self.auto_action.setToolTip("Rebuild the PDF automatically after every change")
        tb.addAction(self.auto_action)
        act("Export PDF…", self.export_pdf, "Ctrl+E")
        act("Export .tex…", self.export_tex)
        act("Open PDF", self.open_external)

        # About: placed in the application menu on macOS, in Help elsewhere.
        about = QAction("About Gibbs Profile", self)
        about.setMenuRole(QAction.AboutRole)
        about.triggered.connect(self.show_about)
        self.menuBar().addMenu("Help").addAction(about)

    def show_about(self):
        QMessageBox.about(
            self, "About Gibbs Profile",
            f"<b>Gibbs Profile</b> v{__version__}<br>"
            "Gibbs free-energy profiles from a spreadsheet, typeset with LaTeX (pgfplots).")

    def _make_preview(self):
        if QPdfView is None:
            return QLabel("PDF preview needs PySide6 QtPdf; use 'Open PDF'.")
        self.pdf_doc = QPdfDocument(self)
        view = QPdfView()
        view.setDocument(self.pdf_doc)
        view.setPageMode(QPdfView.PageMode.SinglePage)
        view.setZoomMode(QPdfView.ZoomMode.FitInView)
        pal = view.palette()
        pal.setColor(QPalette.Dark, QColor(232, 236, 242))
        view.setPalette(pal)
        return view

    def _make_latex_panel(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 6, 0, 0)
        row = QHBoxLayout()
        self.edit_check = QCheckBox("Edit LaTeX manually")
        self.edit_check.toggled.connect(self._toggle_manual)
        self.revert_btn = QPushButton("Revert to generated")
        self.revert_btn.clicked.connect(self._revert_manual)
        row.addWidget(self.edit_check)
        row.addStretch()
        row.addWidget(self.revert_btn)
        lay.addLayout(row)
        self.banner = QLabel("Manual LaTeX: changes in the sheet are not applied until you revert.")
        self.banner.setObjectName("banner")
        self.banner.setWordWrap(True)
        lay.addWidget(self.banner)
        self.tex_edit = QPlainTextEdit()
        self.tex_edit.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.tex_edit.setFont(QFont("Menlo" if IS_MAC else "DejaVu Sans Mono", 11))
        self.tex_edit.textChanged.connect(self._tex_typed)
        lay.addWidget(self.tex_edit)
        return w

    # ---- sheets
    def table(self) -> SheetTable | None:
        return self.tabs.currentWidget()

    def sheet(self) -> Sheet | None:
        t = self.table()
        return t.sheet if t else None

    def _add_tab(self, sheet: Sheet):
        t = SheetTable(sheet)
        t.edited.connect(self._sheet_edited)
        self.tabs.addTab(t, sheet.name)
        return t

    def new_workbook(self, example=False):
        if not self._confirm_discard():
            return
        self.book = Workbook([Sheet("Sheet1", example_grid() if example else
                                    [["red", "path 1"], ["RC", 0.0]])])
        self.path = None
        self._reload_tabs()
        self.dirty = False
        self._title()

    def _reload_tabs(self):
        self.tabs.blockSignals(True)
        while self.tabs.count():
            self.tabs.widget(0).deleteLater()
            self.tabs.removeTab(0)
        for sh in self.book.sheets:
            self._add_tab(sh)
        self.tabs.blockSignals(False)
        self.tabs.setCurrentIndex(0)
        self._sheet_switched(0)

    def add_sheet(self):
        name = self.book.unique_name()
        sh = Sheet(name, [["blue", "path 1"], ["RC", 0.0]])
        self.book.sheets.append(sh)
        self._add_tab(sh)
        self.tabs.setCurrentIndex(self.tabs.count() - 1)
        self._mark_dirty()

    def rename_sheet(self, index=None):
        index = self.tabs.currentIndex() if index is None or index < 0 else index
        t = self.tabs.widget(index)
        if t is None:
            return
        name, ok = QInputDialog.getText(self, "Rename sheet", "Sheet name:", text=t.sheet.name)
        name = name.strip()[:31]
        if ok and name and name != t.sheet.name:
            if any(s.name == name for s in self.book.sheets):
                QMessageBox.warning(self, "Rename sheet", f"A sheet named '{name}' already exists.")
                return
            t.sheet.name = name
            self.tabs.setTabText(index, name)
            self._mark_dirty()

    def duplicate_sheet(self, index):
        src = self.tabs.widget(index).sheet
        sh = Sheet(self.book.unique_name(src.name + " copy "), [list(r) for r in src.grid],
                   dict(src.settings), src.manual_tex)
        self.book.sheets.insert(index + 1, sh)
        t = SheetTable(sh)
        t.edited.connect(self._sheet_edited)
        self.tabs.insertTab(index + 1, t, sh.name)
        self.tabs.setCurrentIndex(index + 1)
        self._mark_dirty()

    def delete_sheet(self, index):
        if self.tabs.count() <= 1:
            QMessageBox.information(self, "Delete sheet", "A workbook needs at least one sheet.")
            return
        t = self.tabs.widget(index)
        if QMessageBox.question(self, "Delete sheet", f"Delete sheet '{t.sheet.name}'?") != QMessageBox.Yes:
            return
        self.book.sheets.remove(t.sheet)
        self.tabs.removeTab(index)
        t.deleteLater()
        self._mark_dirty()

    def _tab_menu(self, pos):
        index = self.tabs.tabBar().tabAt(pos)
        if index < 0:
            return
        m = QMenu(self)
        m.addAction("Rename…", lambda: self.rename_sheet(index))
        m.addAction("Duplicate", lambda: self.duplicate_sheet(index))
        m.addAction("Delete", lambda: self.delete_sheet(index))
        m.exec(self.tabs.tabBar().mapToGlobal(pos))

    def _tab_moved(self, *_):
        self.book.sheets = [self.tabs.widget(i).sheet for i in range(self.tabs.count())]
        self._mark_dirty()

    def _sheet_switched(self, _index):
        sh = self.sheet()
        if sh is None:
            return
        self.settings.load(sh)
        self.edit_check.blockSignals(True)
        self.edit_check.setChecked(sh.manual_tex is not None)
        self.edit_check.blockSignals(False)
        self._apply_manual_state()
        self.refresh_tex()
        pdf = self.last_pdf.get(sh.name)
        if pdf and os.path.exists(pdf):
            self._show_pdf(pdf)
        else:
            self.build()

    # ---- LaTeX
    def _sheet_edited(self):
        self._mark_dirty()
        self.tex_timer.start()

    def refresh_tex(self):
        sh = self.sheet()
        if sh is None:
            return
        if sh.manual_tex is not None:
            tex = sh.manual_tex
        else:
            try:
                tex = tex_from_grid(sh.grid, sh.settings)
            except SheetError as exc:
                self.statusBar().showMessage(f"Sheet: {exc}")
                return
        if tex != self.tex_edit.toPlainText():
            self._updating_tex = True
            sb = self.tex_edit.verticalScrollBar().value()
            self.tex_edit.setPlainText(tex)
            self.tex_edit.verticalScrollBar().setValue(sb)
            self._updating_tex = False
            if self.auto_action.isChecked():
                self.auto_timer.start()
        self.statusBar().showMessage("LaTeX updated")

    def current_tex(self) -> str | None:
        sh = self.sheet()
        if sh is None:
            return None
        if sh.manual_tex is not None:
            return sh.manual_tex
        try:
            return tex_from_grid(sh.grid, sh.settings)
        except SheetError as exc:
            self.statusBar().showMessage(f"Sheet: {exc}")
            return None

    def _toggle_manual(self, on):
        sh = self.sheet()
        if sh is None:
            return
        if on:
            sh.manual_tex = self.tex_edit.toPlainText()
        else:
            if sh.manual_tex is not None and QMessageBox.question(
                    self, "Stop manual editing",
                    "Discard your manual LaTeX edits and use the code generated from the sheet again?"
            ) != QMessageBox.Yes:
                self.edit_check.blockSignals(True)
                self.edit_check.setChecked(True)
                self.edit_check.blockSignals(False)
                return
            sh.manual_tex = None
            self.refresh_tex()
        self._apply_manual_state()
        self._mark_dirty()

    def _revert_manual(self):
        if self.edit_check.isChecked():
            self.edit_check.setChecked(False)

    def _apply_manual_state(self):
        manual = self.sheet() is not None and self.sheet().manual_tex is not None
        self.tex_edit.setReadOnly(not manual)
        self.banner.setVisible(manual)
        self.revert_btn.setEnabled(manual)

    def _tex_typed(self):
        if self._updating_tex:
            return
        sh = self.sheet()
        if sh is not None and sh.manual_tex is not None:
            sh.manual_tex = self.tex_edit.toPlainText()
            self._mark_dirty()
            if self.auto_action.isChecked():
                self.auto_timer.start(1500)

    # ---- build
    def _pdf_target(self, sh: Sheet) -> Path:
        if self.path:
            stem = self.path.with_suffix("")
            return stem.with_name(f"{stem.name}_{sh.name}.pdf") if len(self.book.sheets) > 1 \
                else stem.with_suffix(".pdf")
        return self.tmpdir / f"{sh.name}.pdf"

    def build(self):
        sh = self.sheet()
        tex = self.current_tex()
        if sh is None or tex is None:
            return
        if not find_pdflatex():
            self.statusBar().showMessage("pdflatex not found - install TeX Live / MacTeX")
            return
        job_id = uuid.uuid4().hex
        self.current_job = (job_id, sh.name, str(self._pdf_target(sh)))
        out = str(self.tmpdir / f"preview-{job_id}.pdf")
        job = BuildJob(job_id, tex, out)
        job.signals.done.connect(self._built)
        job.signals.failed.connect(self._build_failed)
        self.statusBar().showMessage("Compiling LaTeX…")
        self.pool.start(job)

    def _built(self, job_id, pdf):
        if not self.current_job or job_id != self.current_job[0]:
            return
        _, name, target = self.current_job
        try:
            Path(target).parent.mkdir(parents=True, exist_ok=True)
            Path(target).write_bytes(Path(pdf).read_bytes())
        except OSError as exc:
            self.statusBar().showMessage(f"Could not write {target}: {exc}")
            target = pdf
        old = self.last_pdf.get(name)
        self.last_pdf[name] = pdf
        if self.sheet() and self.sheet().name == name:
            self._show_pdf(pdf)
        if old and old != pdf and old.startswith(str(self.tmpdir)):
            QTimer.singleShot(2000, lambda: Path(old).unlink(missing_ok=True))
        where = target if self.path else "preview (save the workbook to keep the PDF next to it)"
        self.statusBar().showMessage(f"PDF built: {where}")

    def _build_failed(self, job_id, message, log):
        if not self.current_job or job_id != self.current_job[0]:
            return
        self.statusBar().showMessage(message.splitlines()[0] + " - see the LaTeX tab")
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle("LaTeX error")
        box.setText(message)
        if log:
            box.setDetailedText(log[-6000:])
        box.show()

    def _show_pdf(self, pdf):
        if QPdfView is not None:
            self.pdf_doc.load(pdf)

    def export_pdf(self):
        sh = self.sheet()
        tex = self.current_tex()
        if tex is None:
            return
        fn, _ = QFileDialog.getSaveFileName(self, "Export PDF", str(self._pdf_target(sh).name), "PDF (*.pdf)")
        if fn:
            try:
                compile_pdf(tex, fn)
                self.statusBar().showMessage(f"Wrote {fn}")
            except LatexError as exc:
                QMessageBox.warning(self, "LaTeX error", str(exc))

    def export_tex(self):
        tex = self.current_tex()
        if tex is None:
            return
        fn, _ = QFileDialog.getSaveFileName(self, "Export LaTeX", f"{self.sheet().name}.tex", "LaTeX (*.tex)")
        if fn:
            Path(fn).write_text(tex, encoding="utf-8")
            self.statusBar().showMessage(f"Wrote {fn}")

    def open_external(self):
        sh = self.sheet()
        pdf = self.last_pdf.get(sh.name) if sh else None
        target = self._pdf_target(sh) if sh else None
        path = str(target) if target and target.exists() else pdf
        if path:
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    # ---- files
    def open_dialog(self):
        if not self._confirm_discard():
            return
        fn, _ = QFileDialog.getOpenFileName(self, "Open workbook", "", OPEN_FILTER)
        if fn:
            self.open_path(fn)

    def open_path(self, fn):
        try:
            book = load(fn)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "Open", f"Could not open {fn}:\n{exc}")
            return
        if not book.sheets:
            book.sheets.append(Sheet("Sheet1", []))
        self.book = book
        p = Path(fn)
        # .xlsx, .ods and .numbers are written back; .xlsm/.csv are saved via "Save As"
        self.path = p if p.suffix.lower() in SAVE_FORMATS else None
        self._import_source = p
        self.last_pdf.clear()
        self._reload_tabs()
        self.dirty = False
        self._title()

    def save(self):
        if self.path is None:
            return self.save_as()
        try:
            save(self.book, self.path)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "Save", str(exc))
            return False
        self.dirty = False
        self._title()
        self.statusBar().showMessage(f"Saved {self.path}")
        self.build()
        return True

    def save_as(self):
        src = self.path or getattr(self, "_import_source", None)
        ext = src.suffix.lower() if src and src.suffix.lower() in SAVE_FORMATS else ".xlsx"
        default = str(src.with_suffix(ext)) if src else f"diagram{ext}"
        filters = {".xlsx": "Excel workbook (*.xlsx)", ".ods": "OpenDocument spreadsheet (*.ods)",
                   ".numbers": "Numbers document (*.numbers)"}
        fn, chosen = QFileDialog.getSaveFileName(self, "Save workbook", default,
                                                 ";;".join(filters.values()), filters[ext])
        if not fn:
            return False
        p = Path(fn)
        if p.suffix.lower() not in SAVE_FORMATS:
            p = p.with_suffix(next((e for e, f in filters.items() if f == chosen), ".xlsx"))
        self.path = p
        return self.save()

    def _mark_dirty(self):
        if not self.dirty:
            self.dirty = True
            self._title()

    def _title(self):
        name = self.path.name if self.path else "Untitled"
        self.setWindowTitle(f"{name}{' •' if self.dirty else ''} - Gibbs Profile")
        self.setWindowModified(self.dirty)

    def _confirm_discard(self) -> bool:
        if not self.dirty:
            return True
        r = QMessageBox.question(self, "Unsaved changes", "Save changes to the current workbook?",
                                 QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
        if r == QMessageBox.Save:
            return bool(self.save())
        return r == QMessageBox.Discard

    def closeEvent(self, ev):
        if self._confirm_discard():
            ev.accept()
        else:
            ev.ignore()


def main(argv=None) -> int:
    argv = sys.argv if argv is None else argv
    app = QApplication(argv)
    app.setApplicationName("Gibbs Profile")
    app.setApplicationVersion(__version__)
    icon = Path(__file__).resolve().parent / "resources" / "AppIcon.png"
    if icon.exists():             # window / task-bar icon (Linux); macOS uses the .icns
        app.setWindowIcon(QIcon(str(icon)))
    win = MainWindow(argv[1] if len(argv) > 1 else None)
    win.show()
    glass = apply_native_glass(win)
    app.setStyleSheet(stylesheet(translucent=glass))
    if glass:
        win.setAttribute(Qt.WA_TranslucentBackground, True)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
