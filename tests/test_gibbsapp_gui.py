import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from gibbsapp.gui import MainWindow  # noqa: E402
from gibbsapp.workbook import load  # noqa: E402


@pytest.fixture
def win(qapp_holder=[]):
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    qapp_holder.append(app)
    w = MainWindow()
    w.auto_action.setChecked(False)
    yield w
    w.dirty = False
    w.close()


def test_sheet_edit_updates_latex(win):
    t = win.table()
    t.item(2, 1).setText("7.7")              # TS1_0: 0.9 -> 7.7
    win.refresh_tex()
    assert r"\mathbf{7.7}" in win.tex_edit.toPlainText()


def test_manual_edit_is_kept_and_saved(win, tmp_path):
    win.edit_check.setChecked(True)
    assert not win.tex_edit.isReadOnly()
    win.tex_edit.setPlainText(win.tex_edit.toPlainText() + "% my edit\n")
    win.table().item(2, 1).setText("9.9")    # sheet edit must not override manual code
    win.refresh_tex()
    assert "% my edit" in win.tex_edit.toPlainText()
    win.path = tmp_path / "m.xlsx"
    win.auto_action.setChecked(False)
    from gibbsapp.workbook import save
    save(win.book, win.path)
    assert "% my edit" in load(win.path).sheets[0].manual_tex


def test_add_rename_duplicate_sheets(win, monkeypatch):
    win.add_sheet()
    assert win.tabs.count() == 2 and len(win.book.sheets) == 2
    monkeypatch.setattr(QtWidgets.QInputDialog, "getText", lambda *a, **k: ("Mechanism B", True))
    win.rename_sheet(1)
    assert win.book.sheets[1].name == "Mechanism B"
    win.duplicate_sheet(0)
    assert win.tabs.count() == 3
    assert win.book.sheets[1].grid == win.book.sheets[0].grid


def test_paste_tab_separated(win):
    win.add_sheet()
    t = win.table()
    QtWidgets.QApplication.clipboard().setText("green\tB\nR\t0\nTS\t12.5\n")
    t.setCurrentCell(0, 2)
    t.paste()
    assert t.sheet.grid[2][2:4] == ["TS", "12.5"]
