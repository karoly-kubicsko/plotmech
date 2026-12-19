"""Release notes of a Gibbs Profile version: python3 .github/release_notes.py VERSION SHA"""
import sys

CHANGES = {
    "1.0": "Gibbs Profile app: spreadsheet (several sheets) -> pgfplots/TikZ figure compiled to PDF, "
           "live preview, editable LaTeX, per-sheet settings, opens and saves .xlsx/.ods/.numbers, "
           "automatic label placement, Liquid Glass window on macOS.",
    "2.0": "ΔG‡/ΔG arrows ('auto' = largest barrier of each path, or between two labels) in the "
           "Settings; new app icon; one command 'gibbsapp' (window) and 'gibbsapp build' (PDF without "
           "the window). Also in the repository: ΔG‡ arrows in plotMech.py, kcal·mol⁻¹ axis label in plotmech.",
}

version, sha = sys.argv[1], sys.argv[2]
print(f"""Gibbs Profile {version}: {CHANGES.get(version, "see README, section Versions.")}

Built from {sha[:12]} by GitHub Actions.

| File | For |
|---|---|
| `Gibbs-Profile-{version}-macOS-x86_64.zip` | Intel Macs |
| `Gibbs-Profile-{version}-macOS-arm64.zip` | Apple silicon Macs (M1 and later) |
| `Gibbs-Profile-{version}-Linux-x86_64.tar.gz` | Linux (x86-64) |

macOS: unzip and move `Gibbs Profile.app` to Applications. The app is ad-hoc signed, not notarised: \
the first time, open it and choose System Settings > Privacy & Security > Open Anyway, or run \
`xattr -dr com.apple.quarantine "/Applications/Gibbs Profile.app"`.

Linux: `tar -xzf Gibbs-Profile-{version}-Linux-x86_64.tar.gz` and run `Gibbs Profile/Gibbs Profile`.

LaTeX is not included: install MacTeX (macOS) or TeX Live with pgfplots and mhchem (Linux).""")
