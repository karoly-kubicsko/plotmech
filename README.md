# plotmech

Publication-ready **Gibbs free-energy profiles** generated entirely by
matplotlib from a short YAML description. Labels, energy values, ΔG‡/ΔG
arrows, structure images and legends are placed automatically, so the figure
needs **no post-editing in Inkscape**. To change something, edit the YAML
(or pass `--set` overrides) and re-render. The whole figure is reproducible
from one text file.

![example](examples/competing_pathways.png)

## Spreadsheet workflow (`plotMech.py`)

The group's original spreadsheet layout still works. It now reads `.ods`,
`.xlsx`/`.xls`, `.numbers` and `.csv`, and labels/values are placed without
overlaps, so the Inkscape step is no longer needed:

```bash
python3 plotMech.py mech.ods            # -> mech.pdf
python3 plotMech.py mech.numbers -o mech.pdf mech.png
python3 plotMech.py mech.xlsx --watch   # re-render whenever the sheet is saved
```

```
red | mechA | blue | mechB | green | mechC     <- colour | mechanism name
A   |  0.0  |  E   |  5.0  |  I    |  3.4
B   | 38.0  |  F   | 22.5  |  J    | 15.8
```

Colour names from `utility.Nice()` (red, blue, Nblue, green, yellow, black,
gray1–gray5) or any hex code. `utility.py` is no longer required. If one label
needs a manual fix, put it in a style file (`--style fix.yaml`):

```yaml
pathways_overrides:
  mechA:
    B: {name_position: below, offset: {energy: [0, -3]}}
```

![spreadsheet example](examples/mech_edit2.png)

## Fonts

All text (tick numbers, axis label, labels) is typeset by LaTeX when a LaTeX
installation is found (`figure.usetex: auto`, the default; needs `latex`,
`dvipng`/ghostscript and the `type1cm` package, e.g. MacTeX). Without LaTeX,
matplotlib's Computer Modern fonts are used, so the look stays the same.

## Installation

```bash
pip install -e .          # provides the `plotmech` command
```

Requires Python ≥ 3.9, matplotlib ≥ 3.6, numpy, PyYAML.

## Workflow

```bash
plotmech template my_reaction.yaml          # annotated starting file
plotmech table   my_reaction.yaml           # check the relative energies
plotmech render  my_reaction.yaml -f pdf,svg,png
plotmech watch   my_reaction.yaml           # re-renders on every save
plotmech render  my_reaction.yaml -s style.connector=smooth -s figure.size=[3.3,2.6]
```

`--set/-s KEY=VALUE` changes any setting without editing the file (values are
YAML; list items by index, e.g. `pathways.1.points.2.offset={name:[0,-4]}`).

From Python:

```python
import plotmech
plotmech.render("my_reaction.yaml", ["fig.pdf", "fig.png"])
```

## Profile file

```yaml
energy:
  input_unit: hartree        # kcal/mol | kJ/mol | eV | hartree
  unit: kcal/mol             # plotted unit
  reference: R               # zero point (required for absolute energies)
style:
  connector: dashed          # dashed | solid | dotted | smooth | none
  energy_position: above
  name_position: below
pathways:
  - name: Pathway A
    points:
      - {name: R,   G: [-1234.567890, -76.432100]}   # lists are summed (separated fragments)
      - {name: TS1, G: -1310.966540, ts: true, label: "TS$_1$"}
      - {name: P,   G: -1311.030000}
annotations:
  - {type: barrier, pathway: 0, from: R, to: TS1}  # ΔG‡ arrow, value computed
```

See `plotmech/template.yaml` for every option, and `examples/`.

### Per-point options

| key | meaning |
|---|---|
| `x` | horizontal position (default: index in the pathway) |
| `ts` | transition state (affects ΔG‡ symbol, optional `ts_marker`) |
| `label`, `energy_label` | displayed text (matplotlib mathtext, or LaTeX with `usetex`) |
| `name_position`, `energy_position` | `above`/`below`, fixed (not changed by the solver) |
| `offset: {name: [dx, dy], energy: [dx, dy]}` | manual nudge in points, applied after automatic placement |
| `image: {file, zoom, offset}` | structure picture attached to the point (PNG) |
| `connect: false`, `bar: false`, `show_name/show_energy: false`, `color`, `fontsize` | |

### Annotations

`barrier`/`delta` (double arrow between two points of a pathway with ΔG text),
`text`, `arrow`, `image`, `hline`.

## Automatic label placement

Each point gets a text block above and below its bar. Offsets are in
typographic points, so they do not depend on the energy scale. An iterative
solver in display space then:

1. flips a block to the other side of its bar if it overlaps another bar,
   annotation, image or the legend;
2. separates overlapping blocks vertically, always moving them *away* from
   their own bar;
3. resolves the "sandwich" case (a label below a higher bar meeting a label
   above a lower bar) by moving one block to the outer side.

Afterwards the axis limits are enlarged until all labels fit. Coincident
points in different pathways (same name, x and G, e.g. a shared reactant) are
labelled once. In the rare case where the result is not what you want,
fix the side (`name_position`) or nudge it (`offset`). The fix stays in the
YAML and survives every re-render.

## Output

PDF/SVG keep text as text (TrueType embedding, `svg.fonttype: none`), so the
files can still be opened in Inkscape/Illustrator if needed. `figure.usetex:
true` typesets all text with LaTeX for consistency with a TikZ/LaTeX manuscript.

## Tests

```bash
pip install -e .[test] && pytest
```
