"""ΔG‡ arrows: shared parser, Gibbs Profile (LaTeX), plotMech.py, and the axis label."""
import importlib.util
from pathlib import Path

import pytest

from gibbsapp.arrows import ArrowError, ArrowPoint, parse_arrows
from gibbsapp.latex import tex_from_grid
from gibbsapp.workbook import Sheet, Workbook, load, save

ROOT = Path(__file__).resolve().parents[1]

# the single path of the second example figure (R, TS1, INT1, TS2, P)
PATH = [ArrowPoint("R", 0.0, 0), ArrowPoint("TS_1", 21.0, 1), ArrowPoint("INT_1", -7.8, 2),
        ArrowPoint("TS_2", 15.7, 3), ArrowPoint("P", -18.8, 4)]
GRID = [["black", "mech"], ["R", 0.0], ["TS_1", 21.0], ["INT_1", -7.8], ["TS_2", 15.7], ["P", -18.8]]


def test_auto_is_largest_barrier():
    (a,) = parse_arrows("auto", [PATH], ["mech"])
    assert (a.i_from, a.i_to, a.barrier) == (2, 3, True)   # INT1 -> TS2 = 23.5, not R -> TS1 = 21.0


def test_explicit_arrows_and_symbols():
    two = [PATH, [ArrowPoint("TS1-B", 3.0, 1), ArrowPoint("P-B", 1.0, 2)]]
    arrows = parse_arrows("INT_1 -> TS_2\nmech: R - P left; TS1-B - P-B", two, ["mech", "other"])
    assert [(a.path, a.i_from, a.i_to, a.side, a.barrier) for a in arrows] == [
        (0, 2, 3, "right", True), (0, 0, 4, "left", False), (1, 0, 1, "right", False)]


@pytest.mark.parametrize("spec", ["X - P", "R - R", "R P", "zzz: R - P", "auto nope"])
def test_bad_specs(spec):
    with pytest.raises(ArrowError):
        parse_arrows(spec, [PATH], ["mech"])


def test_latex_contains_arrows():
    tex = tex_from_grid(GRID, {"arrows": "auto\nR - P"})
    assert tex.count("<->") == 2
    assert r"$\Delta G^{\ddagger} = 23.5$" in tex and r"$\Delta G = -18.8$" in tex


def test_arrows_saved_in_workbook(tmp_path):
    for ext in (".xlsx", ".ods", ".numbers"):
        f = save(Workbook([Sheet("S", GRID, {"arrows": "auto\nR - P"})]), tmp_path / f"a{ext}")
        assert load(f).sheets[0].settings["arrows"] == "auto\nR - P"


def test_plotmech_axis_label_has_cdot():
    from plotmech.config import UNIT_LABEL
    assert r"\cdot" in UNIT_LABEL["kcal/mol"] and r"\cdot" in UNIT_LABEL["kj/mol"]


def test_plotMech_py_barriers(tmp_path):
    spec = importlib.util.spec_from_file_location("plotMech_script", ROOT / "plotMech.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    style = tmp_path / "style.yaml"
    style.write_text("barriers: [auto]\n")
    cfg = mod.build_profile(ROOT / "examples" / "mech_edit2.ods", style, [], ["mechA: A - D"])
    bars = [a for a in cfg["annotations"] if a["type"] == "barrier"]
    assert len(bars) == 4 and bars[-1]["symbol"] == "delta"
    out = tmp_path / "f.png"
    assert mod.main([str(ROOT / "examples" / "mech_edit2.ods"), "-b", "auto", "-o", str(out)]) == 0
    assert out.stat().st_size > 1000
