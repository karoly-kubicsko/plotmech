# plotmech: Gibbs free-energy profiles without post-editing

<p align="center">
  <img src="Icon/AppIcon.png" alt="Gibbs Profile app icon" width="512">
</p>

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

### What you get

There are **two installs**, from the same cloned folder:

* **Gibbs Profile.app** (on Linux: a program folder): the desktop app you
  double-click. Built with `packaging/build_app.sh`; it has no terminal
  command.
* **The Python package** (`pip install -e .` into `.venv`), which gives three
  terminal commands:
  * `gibbsapp`: Gibbs Profile from the terminal. It is **one** command;
    `build` is a word added after it, as in `git commit`:

    | You type | What happens |
    |---|---|
    | `gibbsapp` | opens the Gibbs Profile window |
    | `gibbsapp data.xlsx` | opens the window with that workbook |
    | `gibbsapp build data.xlsx` | makes `data.pdf` without opening a window |
    | `gibbsapp build data.xlsx -b auto -o fig.pdf` | the same, with ΔG‡ arrows and your own file name |

    The window needs `pip install -e ".[app]"` (Qt); `gibbsapp build` works
    without it. (Older versions had a separate `gibbsapp-cli` command; it is
    now `gibbsapp build`.)
  * `python3 plotMech.py`: spreadsheet → matplotlib figure.
  * `plotmech`: YAML file → matplotlib figure.

### Overview

The two installs are independent:

| Program | How it is installed | Contains the others? |
|---|---|---|
| Gibbs Profile | built once into a stand-alone app (`Gibbs Profile.app` on macOS, a program folder on Linux) by `packaging/build_app.sh` | no: it bundles only its own code, Python and Qt |
| plotmech, plotMech.py and the `gibbsapp` command | one Python package, installed with `pip` into a virtual environment `.venv` in the cloned folder | one install gives all three command-line tools; `gibbsapp build` (Gibbs Profile without the window) needs no Qt |

Both use the same cloned folder, and either can be installed without the
other. Python ≥ 3.9 is required. LaTeX is required for Gibbs Profile and
optional for plotmech/plotMech.py (without it they use matplotlib's own
Computer Modern fonts; see [Fonts and LaTeX](#fonts-and-latex)).

### Download the app (no build needed)

Ready-made apps are on the
[Releases page](https://github.com/karoly-kubicsko/plotmech/releases): for each
version a zip for Intel Macs (`…-macOS-x86_64.zip`), one for Apple silicon Macs
(`…-macOS-arm64.zip`) and a Linux archive (`…-Linux-x86_64.tar.gz`). They are
built by GitHub Actions from the version's commit (see [Versions](#versions)).
LaTeX is still needed (MacTeX / TeX Live), as below.

* **macOS**: unzip, move `Gibbs Profile.app` to Applications. The app is
  ad-hoc signed, not notarised, so the first start is blocked: open it once,
  then choose **System Settings → Privacy & Security → Open Anyway**, or run
  `xattr -dr com.apple.quarantine "/Applications/Gibbs Profile.app"`.
* **Linux**: `tar -xzf Gibbs-Profile-<version>-Linux-x86_64.tar.gz`, then run
  `Gibbs Profile/Gibbs Profile` (or move the folder to `~/.local/opt/gibbs-profile`,
  see [Linux](#linux)).

The command-line tools (`gibbsapp build`, plotMech.py, plotmech) are not in
these downloads; install the Python package for them, as below.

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
folder. The `gibbsapp` command is installed the same way (`~/Documents/plotmech/.venv/bin/gibbsapp`;
alias it like `plotmech` if you want); `gibbsapp build data.xlsx` makes the PDF without
the window. The install is *editable*: `git -C ~/Documents/plotmech pull` updates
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
Icon=$HOME/.local/opt/gibbs-profile/_internal/gibbsapp/resources/AppIcon.png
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

Colours (both programs) can be names (`red`, `blue`, `Nblue`, `green`,
`gray1`…`gray5`, `light_cyan`, `dark_blue`, `orange`, … all colours of
`utility.Nice()` and `plot2-cont2.tex`), `R,G,B` (e.g. `0,153,51`) or
`#rrggbb`; plotMech.py also accepts any matplotlib colour name.
Empty value cells mean the path has no point at that step. Examples:
`examples/mech_edit2.{ods,xlsx,numbers}` and `examples/plot2-cont2.xlsx`.

---

## 1. Gibbs Profile app

Installation: [macOS](#macos), [Linux](#linux).

A desktop application for macOS and Linux. It turns the sheet into the
pgfplots/TikZ code of `plot2-cont2.tex`, generalised to **any number of
reaction steps and paths**, and compiles it to PDF with `pdflatex`.

![Gibbs Profile app](docs/gibbsapp.png)

### Quick start

1. Open **Gibbs Profile** (macOS: from Applications or Launchpad; Linux: from
   the application menu or `~/.local/opt/gibbs-profile/Gibbs Profile`). A new
   window contains an example sheet.
2. Type or paste your data in the [spreadsheet layout](#spreadsheet-layout), or
   open an existing file with **Open…** (`.xlsx`, `.ods`, `.numbers`, `.csv`).
3. The PDF preview on the right is rebuilt after every change (*Auto-build*).
4. Adjust the figure in **Settings**, e.g. add `auto` to *ΔG‡ arrows*.
5. **Save** (Ctrl/⌘+S). The PDF is written next to the workbook
   (`<file>.pdf`, or `<file>_<sheet>.pdf` when there are several sheets), or
   use **Export PDF…** / **Export .tex…** to choose the location.

### The window

| Part | What it does |
|---|---|
| **Toolbar** | New (Ctrl/⌘+N), Open… (Ctrl/⌘+O), Save (Ctrl/⌘+S), Save As… (Shift+Ctrl/⌘+S), Add Sheet (Ctrl/⌘+T), **Build PDF** (Ctrl/⌘+B), *Auto-build* on/off, Export PDF… (Ctrl/⌘+E), Export .tex…, Open PDF (in the system PDF viewer) |
| **Sheet** | works like Excel. Sheets are tabs: `+` adds one, double-click renames, right-click → Rename / Duplicate / Delete. Copy and paste to and from Excel, Numbers or LibreOffice (Ctrl/⌘+C / V, tab-separated); Delete/Backspace clears the selection. Right-click a cell: insert row above/below, delete row, insert a path (2 columns), delete column, copy, paste, clear. A colour cell shows its colour; an unknown colour is marked and explained in its tooltip. |
| **Preview** | the compiled PDF of the current sheet. LaTeX errors are shown with the relevant part of the log; sheet errors (e.g. a text in a value cell) name the cell, e.g. `D7`. |
| **LaTeX** | the generated pgfplots code. Tick **Edit LaTeX manually** to change it by hand: that sheet then uses your code (saved in the workbook) and no longer follows the table, until you click **Revert to generated**. |
| **Settings** | per sheet, saved in the workbook; see below. **Reset to defaults** clears them. |
| **Help → About Gibbs Profile** | version (on macOS: in the *Gibbs Profile* menu). |

### Labels in the sheet

* `TS1_2` is typeset as **TS1**₂ (text after the last `_` becomes a subscript).
* LaTeX can be used directly: `$\mathbf{I}_{3}$`, `\ce{H2O}` (mhchem).
* `&`, `%`, `#` are escaped automatically.
* Values are numbers in kcal/mol relative to the first row; an empty value cell
  means the path has no point at that step.

### Settings

| Setting | Meaning |
|---|---|
| Width, Height | size of the axis box in cm (the PDF is slightly larger: axis labels) |
| y min, y max | axis range; *auto* fits all bars and labels |
| y tick step | distance of the y ticks; *auto* chooses one |
| Decimals | digits of the printed values (0–3) |
| Font size | 10, 11 or 12 pt (document class) |
| Bar length | bar length as a fraction of the step distance |
| Bar width, Connector width | line widths in pt |
| Connector style | dashed, densely dashed, dotted, densely dotted, solid |
| Label colour | *black*, or *path* (each label in its path's colour) |
| Merge identical levels | one bar for equal values at the same step (e.g. the common reactant), labelled RC₀ RC₁ RC₂, in the *Merged level colour* |
| Value at merged start | also print the value of a merged level at step 0 |
| Dots at bar ends | small dots at both bar ends, as in `plot2-cont2.tex` |
| Legend | path names (row 1) above the plot |
| y label | LaTeX of the y-axis label (default ΔG / (kcal · mol⁻¹)) |
| **ΔG‡ arrows** | vertical arrows with ΔG‡/ΔG values, one per line, e.g. `auto` or `INT1_0 - TS2_0`; see [ΔG‡ arrows](#δg-arrows). A mistake is reported in the status bar. |

### Labels and placement

Each label (`name value`) goes above or below its bar, whichever does not
collide with other labels or bars, preferring *above* for maxima and *below*
for minima; crowded columns get a stacked label list, as in the I3 column of
the original figure. If a single label still needs a manual change, use
*Edit LaTeX manually*.

### Files

* Opens `.xlsx`, `.ods`, `.numbers` and `.csv`; saves as **`.xlsx`, `.ods` or
  `.numbers`** (choose in *Save As*; a file is saved back in the format it was
  opened in). Values are stored as numbers, so the file can still be used in
  Excel, LibreOffice, Numbers or by plotMech.py.
* Settings and manual LaTeX are kept in an extra sheet `_gibbsapp`: hidden in
  `.xlsx` and `.ods`; in `.numbers` (no hidden sheets) a visible last sheet,
  added only when a sheet has its own settings or manual LaTeX.
* Saving rewrites the whole file from the app's data: formatting, charts or
  other content added in Excel, LibreOffice or Numbers is not kept.

### Icon

The app icon (top of this page) shows a free-energy profile with a ΔG‡ arrow.
It is drawn by `Icon/make_icon.py` (Pillow, NumPy), which writes
`Icon/AppIcon.png`, `Icon/AppIcon.icns` (macOS) and the window icon
`gibbsapp/resources/AppIcon.png` (Linux). The previous icon (PyInstaller's
default) is kept in `Icon/previous/`; to build the app with it:

```bash
GIBBS_ICON=previous bash ~/Documents/plotmech/packaging/build_app.sh
```

macOS may keep showing the old icon of an installed app for a while (icon
cache); `touch "/Applications/Gibbs Profile.app"` or logging out and in again
refreshes it.

### Look

On macOS 26 (Tahoe) the window uses Apple's *Liquid Glass* material
(`NSGlassEffectView`), on older macOS the translucent vibrancy material, with
rounded cards and capsule buttons. On Linux the same layout is drawn opaque.
`GIBBSAPP_NO_GLASS=1` turns the glass off.

### Command line (`gibbsapp build`) and running from source

With the Python package installed (see [plotmech and plotMech.py](#installation),
plus `pip install -e ".[app]"` for the window):

```bash
gibbsapp [data.xlsx]                # open the window (needs the "app" extra)
gibbsapp build data.xlsx            # PDF of the first sheet, with its saved settings
gibbsapp build data.ods --sheet Sheet2 -o fig.pdf --tex fig.tex
gibbsapp build data.xlsx --all      # one PDF per sheet
gibbsapp build data.xlsx -b auto -b "R - P"   # ΔG‡/ΔG arrows (replace the saved ones)
```

---

## 2. plotMech.py (spreadsheet → matplotlib)

Installation: [macOS](#macos), [Linux](#linux) (*plotmech and plotMech.py*).

The group's original script, rewritten. It keeps the original look (10×5 in,
`Nice()` colours, thick round bars, dashed connectors, bold labels, `(value)`
format), reads `.ods`, `.xlsx`/`.xls`, `.numbers` and `.csv` in the
[spreadsheet layout](#spreadsheet-layout), and places labels and values without
overlaps. `utility.py` is no longer needed.

![plotMech.py example](examples/mech_edit2.png)

### Usage

```bash
python3 plotMech.py mech.ods                      # -> mech.pdf next to the sheet
python3 plotMech.py mech.numbers -o fig.pdf fig.png fig.svg
python3 plotMech.py mech.xlsx --watch             # re-render on every save (Ctrl+C stops)
python3 plotMech.py mech.ods -b auto              # ΔG‡ arrow: largest barrier of every path
python3 plotMech.py mech.ods -b "mechA: A - B" -b "mechA: A - D left"
python3 plotMech.py mech.ods --style mystyle.yaml # settings and per-label fixes
python3 plotMech.py mech.ods -s style.connector=smooth -s figure.size=[7,4]
```

| Option | Meaning |
|---|---|
| `-o FILE …` | output file(s); format from the extension (pdf, png, svg); default `<sheet>.pdf` |
| `-b SPEC`, `--barrier SPEC` | a [ΔG‡ arrow](#δg-arrows); repeatable |
| `--style FILE` | YAML style file (below) |
| `-s KEY=VALUE` | change one setting, as in [plotmech](#workflow); repeatable |
| `--watch` | re-render whenever the sheet or style file is saved |

In the sheet, append `*` to a label (`B*`) to mark a transition state (ΔG‡
symbol on its arrow). Colours: see [spreadsheet layout](#spreadsheet-layout).

### Style file

Any plotmech setting ([`plotmech/template.yaml`](plotmech/template.yaml)) can
be put in the style file, plus two plotMech.py keys: `barriers` (ΔG‡ arrows)
and `pathways_overrides` (fixes for single labels, by path name and label;
any [per-point option](#per-point-options)). Everything in it survives
re-rendering:

```yaml
figure: {size: [8, 5]}
style: {connector: smooth, energy_in_parentheses: false}
axes: {ylim: [-20, 45]}
barriers:
  - auto mechA
  - "mechB: E - H left"
pathways_overrides:
  mechA:
    B: {name_position: below, offset: {energy: [0, -3]}}
    D: {label: "$\\mathbf{D}^{\\prime}$"}
```

---

## 3. plotmech (YAML → matplotlib)

Installation: [macOS](#macos), [Linux](#linux) (*plotmech and plotMech.py*).

The most flexible of the three: a profile is described in a short YAML file
and drawn with matplotlib. Labels, energy values, ΔG‡/ΔG arrows, structure
images and legends are placed automatically. Energies can be given in
kcal/mol, kJ/mol, eV or as absolute Hartree values. To change something, edit
the YAML (or pass `--set` overrides) and re-render.

![plotmech example](examples/competing_pathways.png)

### Workflow

```bash
plotmech template my_reaction.yaml          # annotated starting file
plotmech table   my_reaction.yaml           # check the relative energies
plotmech render  my_reaction.yaml           # -> my_reaction.pdf
plotmech render  my_reaction.yaml -f pdf,svg,png
plotmech render  my_reaction.yaml -o fig.pdf fig.png
plotmech watch   my_reaction.yaml           # re-renders on every save (also images)
plotmech render  my_reaction.yaml -s style.connector=smooth -s figure.size=[3.3,2.6]
```

`--set/-s KEY=VALUE` changes any setting without editing the file (values are
YAML; list items by index, e.g. `pathways.1.points.2.offset={name:[0,-4]}`).

From Python:

```python
import plotmech
plotmech.render("my_reaction.yaml", ["fig.pdf", "fig.png"])
plotmech.render(profile_dict, ["fig.pdf"], overrides=["style.curve=true"])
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

Main sections (all optional except `pathways`; every key with its default is
in [`plotmech/template.yaml`](plotmech/template.yaml)):

| Section | Important keys |
|---|---|
| `figure` | `size` (inches), `font_family`, `font_size`, `usetex` (`auto`/true/false), `dpi`, `transparent`, `title` |
| `axes` | `ylabel`, `xlabel`, `ylim`, `yticks`, `spines`, `zero_line`, `label_fontsize`, `tick_fontsize` |
| `style` | `bar_width`, `bar_linewidth`, `bar_capstyle`, `connector`, `connector_linewidth`, `curve` (smooth curve instead of bars), `energy_format`, `energy_position`, `name_position`, `energy_in_parentheses`, `ts_marker`, `label_fontsize`, `energy_color`, `name_color`, `avoid_overlaps` |
| `energy` | `input_unit`, `unit`, `reference` |
| `legend` | `show`, `loc`, `frameon`, `fontsize` |
| `pathways` | list of `{name, color, linestyle, linewidth, show_energies, show_names, points}` |
| `annotations` | arrows, texts, images, lines (below) |

#### Per-point options

| key | meaning |
|---|---|
| `name`, `G` | label key and energy (a list of numbers is summed) |
| `x` | horizontal position (default: index in the pathway) |
| `ts` | transition state (ΔG‡ symbol on arrows, optional `ts_marker`) |
| `label`, `energy_label` | displayed text (matplotlib mathtext, or LaTeX with `usetex`) |
| `name_position`, `energy_position` | `above`/`below`, fixed (not changed by the solver) |
| `offset: {name: [dx, dy], energy: [dx, dy]}` | manual nudge in points, applied after automatic placement |
| `image: {file, zoom, offset}` | structure picture attached to the point (PNG) |
| `connect: false`, `bar: false`, `show_name/show_energy: false`, `color`, `fontsize` | |

#### Annotations

| type | keys | draws |
|---|---|---|
| `barrier` / `delta` | `pathway`, `from`, `to` (point names or indices); optional `side` (left/right), `x`, `color`, `text` (default `auto`: ΔG‡ if `to` is a TS, else ΔG), `symbol` (`barrier`/`delta`), `offset`, `fontsize` | vertical double arrow with value and dotted guides |
| `text` | `x`, `y`, `text`, `ha`, `va`, `rotation`, `box`, `color`, `fontsize` | free text |
| `arrow` | `from: [x, y]`, `to: [x, y]`, `text`, `style`, `connection`, `color` | arrow |
| `image` | `file`, `x`, `y`, `zoom` | picture |
| `hline` | `y`, `style`, `color`, `lw` | horizontal line |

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

## Versions

Versions of the Gibbs Profile app (the Python tools in the same repository change along with it):

| Version | Release (Git tag) | Changes |
|---|---|---|
| 2.0 | [`v2.0`](https://github.com/karoly-kubicsko/plotmech/releases/tag/v2.0) | ΔG‡/ΔG arrows (Settings → *ΔG‡ arrows*: `auto` = largest barrier of each path, or between two labels); new app icon; one command `gibbsapp` (window) and `gibbsapp build` (PDF without the window, replaces `gibbsapp-cli`). In the repository also: ΔG‡ arrows in plotMech.py, `kcal·mol⁻¹` axis label in plotmech. |
| 1.0 | [`v1.0`](https://github.com/karoly-kubicsko/plotmech/releases/tag/v1.0) | First version: spreadsheet with several sheets → pgfplots/TikZ figure compiled to PDF with live preview; editable LaTeX; per-sheet settings; opens and saves `.xlsx`, `.ods`, `.numbers`; automatic label placement; Liquid Glass window on macOS. |

The installed app's version is shown under **Gibbs Profile → About Gibbs Profile**
(Linux: **Help → About**). Every build of `main` is published by GitHub Actions
(`.github/workflows/build.yml`) as the release of the version in
`gibbsapp/__init__.py`; earlier versions are built from their commits by
`.github/workflows/releases.yml`. To build a version yourself, check out its tag:

```bash
git clone --branch v1.0 https://github.com/karoly-kubicsko/plotmech.git ~/plotmech-1.0
bash ~/plotmech-1.0/packaging/build_app.sh
```

## Shared information

### ΔG‡ arrows

All three programs draw a vertical double arrow with its value (ΔG‡ = 23.4 or
ΔG = −18.8) between two levels of a path, with dotted guides from the bars.
Arrows over the same energy range are set side by side, and their text is
moved along the arrow (or to its other side) to a place where it covers no bar
or label.

| Program | Where |
|---|---|
| Gibbs Profile | *ΔG‡ arrows* box in Settings (saved with the sheet); `gibbsapp build -b SPEC` |
| plotMech.py | `-b SPEC` (repeatable) or `barriers:` in the style file |
| plotmech | `annotations: [{type: barrier, pathway: 0, from: INT1, to: TS2}]` (see [Annotations](#annotations)) |

Gibbs Profile and plotMech.py use the same short specification, one arrow per
line (or `;`-separated):

| Specification | Arrow |
|---|---|
| `auto` | the largest barrier of every path: max(G_j − G_i) over earlier i and later j |
| `auto mechA` | the same for one path (name from row 1, or its number 1, 2, …) |
| `INT1 - TS2` | between two points, by their labels (the dash needs spaces around it; `->` also works), so `TS1-B` stays one label |
| `mechB: INT1 - TS2` | the same when a label occurs in several paths |
| `… left` / `… right` | optional last word: side of the upper point on which the arrow is drawn (default right) |

The symbol is ΔG‡ when the upper point is a transition state (label marked
with `*` in plotMech.py, label starting with "TS", or a local maximum of the
path) and ΔG otherwise, e.g. `R - P` gives the reaction free energy.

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
