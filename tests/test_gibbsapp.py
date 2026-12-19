import os

import pytest

from gibbsapp.colors import parse_color
from gibbsapp.latex import compute_layout, find_pdflatex, format_label, tex_from_grid
from gibbsapp.profile import SheetError, example_grid, paths_from_grid
from gibbsapp.workbook import Sheet, Workbook, load, save

needs_latex = pytest.mark.skipif(find_pdflatex() is None, reason="pdflatex not installed")


@pytest.mark.parametrize("spec, rgb", [
    ("blue", (0, 115, 153)), ("light_cyan", (15, 140, 207)), ("Light Cyan", (15, 140, 207)),
    ("0,115,153", (0, 115, 153)), ("0 115 153", (0, 115, 153)), ("rgb(1, 2, 3)", (1, 2, 3)),
    ("#0073aa", (0, 115, 170)), ("{204,0,0}", (204, 0, 0)),
])
def test_colors(spec, rgb):
    assert parse_color(spec) == rgb


def test_bad_color_reports_cell():
    with pytest.raises(SheetError, match="A1"):
        paths_from_grid([["notacolour", "x"], ["A", 0]])


def test_bad_number_reports_cell():
    with pytest.raises(SheetError, match="B3"):
        paths_from_grid([["red", "x"], ["A", 0], ["B", "abc"]])


def test_labels():
    assert format_label("TS1_2") == r"\textbf{TS1}$_{2}$"
    assert format_label("RC") == r"\textbf{RC}"
    assert format_label(r"\ce{H2O}") == r"\ce{H2O}"


def _overlap(a, b):
    return a[0] < b[1] and b[0] < a[1]


@pytest.mark.parametrize("nsteps, npaths", [(9, 3), (20, 5), (3, 1), (12, 8)])
def test_arbitrary_size_layout_has_no_collisions(nsteps, npaths):
    import random
    rnd = random.Random(nsteps * 100 + npaths)
    grid = [[c for i in range(npaths) for c in (["red", "blue", "green", "black", "orange",
                                                   "purple", "teal", "gray3"][i], f"p{i}")]]
    for s in range(nsteps):
        row = []
        for i in range(npaths):
            row += [f"S{s}_{i}", 0.0 if s == 0 else round(rnd.uniform(-30, 20), 1)]
        grid.append(row)
    paths = paths_from_grid(grid)
    assert len(paths) == npaths and all(len(p.points) == nsteps for p in paths)
    lay = compute_layout(paths)
    assert lay.nsteps == nsteps
    # every label lies inside the y range and is not stacked onto another label of its column
    per_cm = (lay.ymax - lay.ymin) / 17.0
    from gibbsapp.latex import PT_PER_CM
    h = 1.55 * 11 / PT_PER_CM * per_cm
    for s in range(nsteps):
        ivs = [(lv.y_text - h / 2, lv.y_text + h / 2) for lv in lay.levels if lv.step == s and lv.text]
        for i, a in enumerate(ivs):
            assert lay.ymin <= a[0] and a[1] <= lay.ymax
            for b in ivs[i + 1:]:
                assert not _overlap((a[0] + 1e-4, a[1] - 1e-4), b)


def test_missing_points_and_merge():
    grid = [["red", "a", "blue", "b"], ["R", 0, "R", 0], ["X", 5, None, None], ["P", -3, "P", -4]]
    paths = paths_from_grid(grid)
    assert [len(p.points) for p in paths] == [3, 2]
    tex = tex_from_grid(grid)
    assert "sharedcolor, line width" in tex           # merged reference level
    assert tex.count(r"\addplot[dashed") == 2


@needs_latex
def test_compile_example(tmp_path):
    from gibbsapp.latex import compile_pdf
    out = compile_pdf(tex_from_grid(example_grid()), tmp_path / "x.pdf")
    assert out.read_bytes()[:4] == b"%PDF"


def test_workbook_roundtrip(tmp_path):
    book = Workbook([Sheet("A", example_grid(), {"legend": True}), Sheet("B", [["red", "x"], ["R", 0.0]],
                                                                          manual_tex="%manual\n")])
    p = save(book, tmp_path / "w.xlsx")
    back = load(p)
    assert [s.name for s in back.sheets] == ["A", "B"]
    assert back.sheets[0].settings == {"legend": True}
    assert back.sheets[1].manual_tex == "%manual\n"
    assert paths_from_grid(back.sheets[0].grid)[2].points[1].value == pytest.approx(4.6)


@pytest.mark.parametrize("ext", ["ods", "xlsx", "numbers"])
def test_load_formats(ext):
    here = os.path.join(os.path.dirname(__file__), "..", "examples", f"mech_edit2.{ext}")
    book = load(here)
    assert len(paths_from_grid(book.sheets[0].grid)) == 3


@needs_latex
def test_cli(tmp_path):
    from gibbsapp.cli import main
    p = save(Workbook([Sheet("S", example_grid())]), tmp_path / "d.xlsx")
    assert main([str(p), "--tex", str(tmp_path / "d.tex")]) == 0
    assert (tmp_path / "d.pdf").exists() and (tmp_path / "d.tex").exists()


@pytest.mark.parametrize("ext", [".xlsx", ".ods", ".numbers"])
def test_save_formats_roundtrip(tmp_path, ext):
    grid = [["red", "path 0"], ["TS1_0", "0.9"], ["I1_0", "-24"], ["P", "\u221212.5"]]
    book = Workbook([Sheet("Mech A", grid, {"legend": True}),
                     Sheet("Mech B", example_grid(), manual_tex="% manual\n" + "x" * 50000)])
    p = save(book, tmp_path / f"w{ext}")
    assert p.suffix == ext
    back = load(p)
    assert [s.name for s in back.sheets] == ["Mech A", "Mech B"]      # metadata sheet not listed
    assert back.sheets[0].settings == {"legend": True}
    assert back.sheets[1].manual_tex == "% manual\n" + "x" * 50000
    assert back.sheets[0].grid[0] == ["red", "path 0"]
    assert back.sheets[0].grid[1][0] == "TS1_0"
    values = [r[1] for r in back.sheets[0].grid[1:]]
    assert all(isinstance(v, (int, float)) for v in values)               # stored as numbers
    assert values == pytest.approx([0.9, -24, -12.5])
    assert [len(p.points) for p in paths_from_grid(back.sheets[1].grid)] == [9, 9, 9]


def test_numbers_without_metadata_has_no_extra_sheet(tmp_path):
    from numbers_parser import Document
    p = save(Workbook([Sheet("Only", example_grid())]), tmp_path / "plain.numbers")
    assert [s.name for s in Document(str(p)).sheets] == ["Only"]


def test_unknown_extension_saves_xlsx(tmp_path):
    p = save(Workbook([Sheet("S", example_grid())]), tmp_path / "data.csv")
    assert p.suffix == ".xlsx" and p.exists()


def test_ods_settings_sheet_is_hidden(tmp_path):
    from odf.opendocument import load as odf_load
    from odf.style import Style
    from odf.table import Table
    p = save(Workbook([Sheet("S", example_grid(), {"legend": True})]), tmp_path / "h.ods")
    doc = odf_load(str(p))
    hidden = {st.getAttribute("name") for st in doc.automaticstyles.getElementsByType(Style)
              if any(c.getAttribute("display") == "false" for c in st.childNodes)}
    tables = {t.getAttribute("name"): t.getAttribute("stylename") for t in doc.spreadsheet.getElementsByType(Table)}
    assert tables["_gibbsapp"] in hidden and tables["S"] not in hidden


@needs_latex
def test_gibbsapp_build_command(tmp_path, capsys):
    from gibbsapp.main import main
    p = save(Workbook([Sheet("S", example_grid())]), tmp_path / "d.ods")
    assert main(["build", str(p), "-b", "auto 1", "-o", str(tmp_path / "x.pdf")]) == 0
    assert (tmp_path / "x.pdf").exists()
    assert main(["--help"]) == 0 and "gibbsapp build" in capsys.readouterr().out
