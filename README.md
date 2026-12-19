# plotmech: Gibbs free-energy profiles without post-editing

This repository contains three programs that draw Gibbs free-energy profiles
with every label and value already in its place, so the figures no longer
need manual editing in Inkscape.

| Program | Input | Drawn with | Use it when… |
|---|---|---|---|
| [**Gibbs Profile** app](#1-gibbs-profile-app) | spreadsheet typed in the app's own table, or opened from `.xlsx/.ods/.numbers/.csv` | LaTeX (pgfplots/TikZ, style of `plot2-cont2.tex`) | you want a desktop app with a live PDF preview and editable LaTeX code |
| [**plotMech.py**](#2-plotmechpy-spreadsheet--matplotlib) | spreadsheet file (`.ods/.xlsx/.numbers/.csv`) | matplotlib | you want the group's original script and look, from the command line |
| [**plotmech**](#3-plotmech-yaml--matplotlib) | YAML file | matplotlib | you need extras: Hartree input, ΔG‡ arrows, structure images, curves |

- **Gibbs Profile** and **plotMech.py** read the same spreadsheet layout, so
  the same file works with both (see [the shared layout](#spreadsheet-layout)).
- **plotMech.py** is a small front end to **plotmech**: both use the same
  matplotlib drawing and label-placement code.
- **Gibbs Profile** is independent of the other two: it writes LaTeX source
  and compiles it with `pdflatex`.

## Installation

The three programs are installed separately:

| Program | How it is installed | Contains the others? |
|---|---|---|
| Gibbs Profile | built once into a stand-alone app (`Gibbs Profile.app` on macOS, a program folder on Linux) by `packaging/build_app.sh` | no: it bundles only its own code, Python and Qt |
| plotmech and plotMech.py | one Python package, installed with `pip` into a virtual environment `.venv` in the cloned folder | plotMech.py *is* part of plotmech: one install gives both |

Both use the same cloned folder, and either can be installed without the
other. Python ≥ 3.9 is required. LaTeX is required for Gibbs Profile and
optional for plotmech/plotMech.py (without it they use matplotlib's own
Computer Modern fonts; see [Fonts and LaTeX](#fonts-and-latex)).

### macOS

**Prerequisites**

* Git: `xcode-select --install` (skip if `git --version` works).
* Python ≥ 3.9 from [python.org](https://www.python.org/downloads/macos/)
  (check with `python3 --version`).
* [MacTeX](https://tug.org/mactex/) (contains everything needed by all three
  programs).

**Clone the repository** (once, for both installs below):

```bash
git clone https://github.com/karoly-kubicsko/plotmech.git ~/Documents/plotmech
```

#### Gibbs Profile.app

Needs the prerequisites above (Python and MacTeX).
`packaging/build_app.sh` builds `Gibbs Profile.app` inside a private Python
environment in the cloned folder (`.build-venv`); it never touches your system
Python and compiles nothing (binary packages only, so it also works on Intel
Macs). The download is a few hundred MB; the app is about 300 MB because it
bundles Python and Qt.

Build and install:

```bash
bash ~/Documents/plotmech/packaging/build_app.sh
ditto ~/Documents/plotmech/dist/Gibbs\ Profile.app /Applications/Gibbs\ Profile.app
open /Applications/Gibbs\ Profile.app
```

To update:

```bash
git -C ~/Documents/plotmech pull
bash ~/Documents/plotmech/packaging/build_app.sh
ditto ~/Documents/plotmech/dist/Gibbs\ Profile.app /Applications/Gibbs\ Profile.app
```

The build leaves about 1 GB in the folder (`.build-venv`, `build`, `dist`),
which the installed app does not need; remove it with
`rm -rf ~/Documents/plotmech/{.build-venv,build,dist}`. If iCloud syncs your
Documents folder, clone somewhere else (e.g. `~/plotmech`).

Alternatively, without the clone above, in one line that deletes its own
temporary clone afterwards (run it again to update; plotmech and plotMech.py
are not installed this way):

```bash
git clone https://github.com/karoly-kubicsko/plotmech.git ~/GibbsBuild && ~/GibbsBuild/packaging/build_app.sh && ditto ~/GibbsBuild/dist/"Gibbs Profile.app" "/Applications/Gibbs Profile.app" && rm -rf ~/GibbsBuild && open "/Applications/Gibbs Profile.app"
```

#### plotmech and plotMech.py

```bash
cd ~/Documents/plotmech
python3 -m venv .venv
.venv/bin/pip install --only-binary=:all: --no-binary=odfpy -e .
```

(`--only-binary=:all: --no-binary=odfpy` is required on Intel Macs, where
current `cryptography` releases have no ready-made builds, and harmless on
Apple silicon.) Use them after activating the environment:

```bash
source ~/Documents/plotmech/.venv/bin/activate
plotmech render my_reaction.yaml
python3 ~/Documents/plotmech/plotMech.py mech.ods
deactivate                     # when done
```

or, without activating, add these lines to `~/.zshrc` and open a new terminal:

```bash
alias plotmech="$HOME/Documents/plotmech/.venv/bin/plotmech"
alias plotMech="$HOME/Documents/plotmech/.venv/bin/python $HOME/Documents/plotmech/plotMech.py"
```

Then `plotmech render my_reaction.yaml` and `plotMech mech.ods` work in any
folder. The install is *editable*: `git -C ~/Documents/plotmech pull` updates
both immediately. Keep `.venv` when cleaning up after an app build (only
`.build-venv`, `build` and `dist` can be deleted).

### Linux

**Prerequisites** (Debian/Ubuntu): Git, Python, LaTeX with `pgfplots` and
`mhchem`, `dvipng` (for LaTeX text in plotmech/plotMech.py) and the libraries
Qt needs to open a window:

```bash
sudo apt install git python3 python3-venv \
    texlive-latex-extra texlive-science texlive-pictures dvipng \
    libxcb-cursor0 libxkbcommon-x11-0 libegl1
```

Fedora: `sudo dnf install git python3 texlive-pgfplots texlive-mhchem
texlive-standalone texlive-babel-english texlive-type1cm texlive-dvipng
xcb-util-cursor`.

**Clone the repository** (once, for both installs below):

```bash
git clone https://github.com/karoly-kubicsko/plotmech.git ~/plotmech
```

#### Gibbs Profile

Needs the prerequisites above. Build the program and install it to
`~/.local/opt/gibbs-profile`:

```bash
bash ~/plotmech/packaging/build_app.sh
mkdir -p ~/.local/opt
rm -rf ~/.local/opt/gibbs-profile
cp -r ~/plotmech/dist/"Gibbs Profile" ~/.local/opt/gibbs-profile
~/.local/opt/gibbs-profile/Gibbs\ Profile
```

To update, run `git -C ~/plotmech pull` and repeat the last four commands.

Optional entry in the application menu:

```bash
mkdir -p ~/.local/share/applications
cat > ~/.local/share/applications/gibbs-profile.desktop <<EOF
[Desktop Entry]
Type=Application
Name=Gibbs Profile
Comment=Gibbs free-energy diagrams from a spreadsheet
Exec="$HOME/.local/opt/gibbs-profile/Gibbs Profile" %f
Terminal=false
Categories=Science;Education;
EOF
```

#### plotmech and plotMech.py

```bash
cd ~/plotmech
python3 -m venv .venv
.venv/bin/pip install -e .
```

Use them after `source ~/plotmech/.venv/bin/activate`
(`plotmech render my_reaction.yaml`, `python3 ~/plotmech/plotMech.py mech.ods`),
or add to `~/.bashrc`:

```bash
alias plotmech="$HOME/plotmech/.venv/bin/plotmech"
alias plotMech="$HOME/plotmech/.venv/bin/python $HOME/plotmech/plotMech.py"
```

`git -C ~/plotmech pull` updates both immediately.

---

## Spreadsheet layout

Used by Gibbs Profile and plotMech.py. Each pair of columns is one reaction
path; row 1 holds its colour and name, and each further row is one step
(label | ΔG in kcal/mol, starting from the 0.0 reference state):

| A | B | C | D | … |
|---|---|---|---|---|
| `red` | path 0 | `0,153,51` | path 1 | colour \| name |
| RC_0 | 0.0 | RC_1 | 0.0 | step 0 (reference) |
| TS1_0 | 0.9 | TS1_1 | 2.1 | step 1 |
| … | … | … | … | one row per step |

Colours can be names (`red`, `blue`, `Nblue`, `green`, `light_cyan`, … all
colours of `utility.Nice()` and `plot2-cont2.tex`), `R,G,B` or `#rrggbb`.
Empty value cells mean the path has no point at that step. Examples:
`examples/mech_edit2.{ods,xlsx,numbers}` and `examples/plot2-cont2.xlsx`.

---

## 1. Gibbs Profile app

Installation: [macOS](#macos), [Linux](#linux).

A desktop application for macOS and Linux. It turns the sheet into the
pgfplots/TikZ code of `plot2-cont2.tex`, generalised to **any number of
reaction steps and paths**, and compiles it to PDF.

![Gibbs Profile app](docs/gibbsapp.png)

* **Sheet**: works like Excel, with several sheets as tabs: `+` adds one,
  double-click a tab to rename it, right-click to duplicate or delete it. Copy
  and paste to and from Excel or Numbers works (tab-separated). A label such as
  `TS1_2` is typeset as **TS1**₂, and LaTeX (`\ce{H2O}`, `$\ldots$`) can be used
  as is.
* **Preview**: with *Auto-build* on, the PDF is rebuilt with `pdflatex` after
  every change. *Build PDF* (Ctrl/⌘+B) builds it on demand. Once the workbook is
  saved, the PDF is written next to it (`<file>.pdf`, or `<file>_<sheet>.pdf`
  when there are several sheets).
* **LaTeX**: shows the generated code. Tick *Edit LaTeX manually* to edit it;
  from then on that sheet uses your code, which is saved in the workbook, until
  you click *Revert to generated*.
* **Settings** (per sheet): figure size, y range and ticks, decimals, font size,
  bar and connector style, label colour, merging of identical levels (e.g. the
  common reference state, drawn as one black bar labelled RC₀ RC₁ RC₂), the
  legend, and **ΔG‡ arrows** (see [ΔG‡ arrows](#δg-arrows)).
* **Files**: opens `.xlsx`, `.ods`, `.numbers` and `.csv`, and saves as
  **`.xlsx`, `.ods` or `.numbers`** (choose the format in *Save As*; a file
  opened in one of these formats is saved back in the same format). Values are
  stored as numbers. The settings and any manual LaTeX are kept in an extra
  sheet `_gibbsapp`: hidden in `.xlsx` and `.ods`; in `.numbers` (which has no
  hidden sheets) it is a visible last sheet, added only when a sheet has its own
  settings or manual LaTeX. Saving rewrites the whole file from the app's data,
  so formatting, charts or other content added in Excel, LibreOffice or Numbers
  is not kept.
* **Label placement**: each label goes above or below its bar, whichever is
  collision-free; crowded groups of bars get a stacked label list, as in the I3
  column of the original figure.
* **Look**: on macOS the window uses Apple's *Liquid Glass* material
  (`NSGlassEffectView`, macOS 26 Tahoe), falling back to the translucent
  vibrancy material on older macOS, with rounded glass cards and capsule
  buttons. On Linux the same layout is drawn opaque. `GIBBSAPP_NO_GLASS=1`
  turns the glass off.

### Run from source and command line

With the Python package installed (see [plotmech and plotMech.py](#installation), plus
`pip install -e ".[app]"` for the GUI):

```bash
gibbsapp                      # start the app; or: python -m gibbsapp [file.xlsx]
gibbsapp-cli data.xlsx        # PDF of the first sheet, without the GUI
gibbsapp-cli data.ods --sheet Sheet2 -o fig.pdf --tex fig.tex
gibbsapp-cli data.xlsx --all  # one PDF per sheet
gibbsapp-cli data.xlsx -b auto -b "R - P"   # with ΔG‡/ΔG arrows
```

---

## 2. plotMech.py (spreadsheet → matplotlib)

The group's original script, rewritten. It keeps the original look (10×5 in,
`Nice()` colours, thick round bars, dashed connectors, bold labels, `(value)`
format), reads `.ods`, `.xlsx`/`.xls`, `.numbers` and `.csv` in the
[shared layout](#spreadsheet-layout), and places labels and values without
overlaps. `utility.py` is no longer required, but the Python package must be
installed (see [Installation](#installation)).

```bash
python3 plotMech.py mech.ods            # -> mech.pdf
python3 plotMech.py mech.numbers -o mech.pdf mech.png
python3 plotMech.py mech.xlsx --watch   # re-render whenever the sheet is saved
python3 plotMech.py mech.ods -s style.connector=smooth
python3 plotMech.py mech.ods -b auto    # ΔG‡ arrow for the largest barrier of every path
python3 plotMech.py mech.ods -b "mechA: A - B" -b "mechA: A - D left"
```

The arrows can also be kept in the style file (`barriers: [auto, "mechA: A - B"]`);
see [ΔG‡ arrows](#δg-arrows).

Append `*` to a label to mark a transition state. If one label needs a manual
fix, put it in a style file (`--style fix.yaml`); the fix survives every
re-render:

```yaml
pathways_overrides:
  mechA:
    B: {name_position: below, offset: {energy: [0, -3]}}
```

![plotMech.py example](examples/mech_edit2.png)

---

## 3. plotmech (YAML → matplotlib)

The most flexible of the three: a profile is described in a short YAML file
and drawn with matplotlib. Labels, energy values, ΔG‡/ΔG arrows, structure
images and legends are placed automatically. To change something, edit the
YAML (or pass `--set` overrides) and re-render.

![plotmech example](examples/competing_pathways.png)

### Workflow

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

### Profile file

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

#### Per-point options

| key | meaning |
|---|---|
| `x` | horizontal position (default: index in the pathway) |
| `ts` | transition state (affects ΔG‡ symbol, optional `ts_marker`) |
| `label`, `energy_label` | displayed text (matplotlib mathtext, or LaTeX with `usetex`) |
| `name_position`, `energy_position` | `above`/`below`, fixed (not changed by the solver) |
| `offset: {name: [dx, dy], energy: [dx, dy]}` | manual nudge in points, applied after automatic placement |
| `image: {file, zoom, offset}` | structure picture attached to the point (PNG) |
| `connect: false`, `bar: false`, `show_name/show_energy: false`, `color`, `fontsize` | |

#### Annotations

`barrier`/`delta` (double arrow between two points of a pathway with ΔG text),
`text`, `arrow`, `image`, `hline`.

### Automatic label placement

This solver is used by plotmech and plotMech.py. Each point gets a text block
above and below its bar. Offsets are in typographic points, so they do not
depend on the energy scale. An iterative solver in display space then:

1. flips a block to the other side of its bar if it overlaps another bar,
   annotation, image or the legend;
2. separates overlapping blocks vertically, always moving them *away* from
   their own bar;
3. resolves the "sandwich" case (a label below a higher bar meeting a label
   above a lower bar) by moving one block to the outer side.

Afterwards the axis limits are enlarged until all labels fit. Coincident
points in different pathways (same name, x and G, e.g. a shared reactant) are
labelled once. In the rare case where the result is not what you want, fix the
side (`name_position`) or nudge it (`offset`). The fix stays in the YAML and
survives every re-render.

---

## Shared information

### ΔG‡ arrows

Gibbs Profile and plotMech.py can draw a vertical double arrow with its value
(ΔG‡ = 23.4 or ΔG = −18.8) between two levels, with dotted guides from the
bars, like plotmech's `barrier` annotation. The arrows are given one per line
(Gibbs Profile: *ΔG‡ arrows* field in Settings, saved with the sheet;
`gibbsapp-cli -b`; plotMech.py: `-b` or `barriers:` in the style file):

| Specification | Arrow |
|---|---|
| `auto` | the largest barrier of every path: max(G_j − G_i) over earlier i and later j |
| `auto mechA` | the same for one path (name from row 1, or its number 1, 2, …) |
| `INT1 - TS2` | between two points, by their labels (the dash needs spaces around it; `->` also works), so `TS1-B` stays one label |
| `mechB: INT1 - TS2` | the same when a label occurs in several paths |
| `… left` / `… right` | optional last word: side of the upper point on which the arrow is drawn (default right) |

The symbol is ΔG‡ when the upper point is a transition state (label marked
with `*` in plotMech.py, label starting with "TS", or a local maximum of the
path) and ΔG otherwise. Arrows over the same energy range are set side by side,
and their text is moved along the arrow to a place where it covers no bar or
label.

### Fonts and LaTeX

* **Gibbs Profile** always typesets with real LaTeX (`pdflatex` with
  `pgfplots` and `mhchem`: MacTeX on macOS, TeX Live on Linux).
* **plotmech and plotMech.py** typeset all text (tick numbers, axis label,
  labels) with LaTeX when a LaTeX installation is found (`figure.usetex: auto`,
  the default; needs `latex`, `dvipng` or Ghostscript and the `type1cm`
  package, all included in MacTeX). Without LaTeX, matplotlib's Computer Modern
  fonts are used, so the look stays the same.

### Output

All three programs write vector PDF by default. plotmech and plotMech.py can
also write SVG and PNG; their PDF/SVG keep text as text (TrueType embedding,
`svg.fonttype: none`), so the files can still be opened in
Inkscape/Illustrator if needed. Gibbs Profile can also export the `.tex`
source.

### Tests

The tests cover all three programs (the app's GUI tests run headless):

```bash
pip install -e ".[test,app]" && pytest
```
