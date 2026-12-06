import itertools

import matplotlib

matplotlib.use("Agg")

import pytest
import yaml

import plotmech
from plotmech.config import ProfileError, apply_overrides, normalise
from plotmech.energies import compute_points
from plotmech.layout import LabelLayout

BASE = {
    "pathways": [
        {"name": "A", "points": [{"name": "R", "G": 0}, {"name": "TS", "G": 20, "ts": True},
                                 {"name": "P", "G": -5}]},
        {"name": "B", "points": [{"name": "R", "G": 0}, {"name": "TS'", "G": 20.5, "ts": True},
                                 {"name": "P'", "G": -4.5}]},
    ],
    "annotations": [{"type": "barrier", "pathway": 0, "from": "R", "to": "TS"}],
}


def test_hartree_conversion_and_fragments():
    cfg = normalise({"energy": {"input_unit": "hartree", "reference": "R"},
                     "pathways": [{"points": [{"name": "R", "G": [-1.0, -2.0]},
                                              {"name": "P", "G": -3.01}]}]})
    pts = compute_points(cfg)[0]
    assert pts[0].G == 0
    assert pts[1].G == pytest.approx(-0.01 * 627.5094740631)


def test_hartree_requires_reference():
    cfg = normalise({"energy": {"input_unit": "hartree"},
                     "pathways": [{"points": [{"G": -1.0}]}]})
    with pytest.raises(ProfileError):
        compute_points(cfg)


def test_validation():
    with pytest.raises(ProfileError):
        normalise({"pathways": [{"points": [{"name": "R"}]}]})
    with pytest.raises(ProfileError):
        normalise({"pathways": [{"points": [{"G": 0, "colour": "red"}]}]})


def test_overrides():
    raw = apply_overrides(BASE, ["style.connector=smooth", "pathways.1.color='#ff0000'",
                                 "pathways.0.points.1.offset={name: [0, 5]}"])
    assert raw["style"]["connector"] == "smooth"
    assert raw["pathways"][1]["color"] == "#ff0000"
    assert raw["pathways"][0]["points"][1]["offset"] == {"name": [0, 5]}
    assert "style" not in BASE  # input untouched


def _label_boxes(plot):
    r = plot.fig.canvas.get_renderer()
    return [b for b in plot.layout.extents(r)]


@pytest.mark.parametrize("connector", ["dashed", "smooth", "none"])
def test_no_label_overlaps(tmp_path, connector):
    cfg = normalise(apply_overrides(BASE, [f"style.connector={connector}"]))
    plot = plotmech.ProfilePlot(cfg)
    plot.draw()
    boxes = _label_boxes(plot)
    for a, b in itertools.combinations(boxes, 2):
        assert not LabelLayout._overlap(a, b)
    # every label lies inside the axes
    axbox = plot.ax.get_window_extent()
    for b in boxes:
        assert axbox.y0 <= b.y0 and b.y1 <= axbox.y1
    plot.save([tmp_path / "out.pdf", tmp_path / "out.svg"])
    assert (tmp_path / "out.pdf").stat().st_size > 0
    plot.close()


def test_render_from_file(tmp_path):
    f = tmp_path / "p.yaml"
    f.write_text(yaml.safe_dump(BASE))
    written = plotmech.render(f, tmp_path / "p.png", overrides=["style.curve=true"])
    assert written[0].exists()


def test_cli(tmp_path):
    from plotmech.cli import main
    f = tmp_path / "p.yaml"
    f.write_text(yaml.safe_dump(BASE))
    assert main(["render", str(f), "-f", "pdf,png"]) == 0
    assert (tmp_path / "p.pdf").exists() and (tmp_path / "p.png").exists()
    assert main(["table", str(f)]) == 0
    assert main(["template", str(tmp_path / "t.yaml")]) == 0
    assert main(["render", str(tmp_path / "t.yaml")]) == 0


@pytest.mark.parametrize("ext", ["ods", "xlsx", "numbers"])
def test_spreadsheet_formats(ext):
    from pathlib import Path
    from plotmech.spreadsheet import read_spreadsheet
    f = Path(__file__).parent.parent / "examples" / f"mech_edit2.{ext}"
    pws = read_spreadsheet(f)
    assert [p["name"] for p in pws] == ["mechA", "mechB", "mechC"]
    assert [p["color"] for p in pws] == ["red", "blue", "green"]
    assert [pt["name"] for pt in pws[2]["points"]] == ["I", "J", "K", "L"]
    assert pws[0]["points"][3]["G"] == pytest.approx(-13.5)


def test_plotMech_script(tmp_path):
    import importlib.util, pathlib
    root = pathlib.Path(__file__).parent.parent
    spec = importlib.util.spec_from_file_location("plotMech", root / "plotMech.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    out = tmp_path / "m.pdf"
    assert mod.main([str(root / "examples" / "mech_edit2.ods"), "-o", str(out)]) == 0
    assert out.exists()
