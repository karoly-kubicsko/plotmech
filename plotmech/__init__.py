"""plotmech - publication-ready Gibbs free-energy profiles from a YAML description."""
from .config import ProfileError, apply_overrides, load, normalise
from .energies import compute_points, energy_table
from .render import ProfilePlot

__all__ = ["ProfilePlot", "ProfileError", "load", "normalise", "apply_overrides",
           "compute_points", "energy_table", "render"]
__version__ = "0.1.0"


def render(profile, outputs, overrides=None):
    """Render *profile* (path or mapping) to one or more output files."""
    import yaml
    from pathlib import Path

    base_dir = "."
    if isinstance(profile, (str, Path)):
        base_dir = str(Path(profile).resolve().parent)
        with open(profile, encoding="utf-8") as fh:
            profile = yaml.safe_load(fh) or {}
    if overrides:
        profile = apply_overrides(profile, overrides)
    cfg = normalise(profile)
    cfg["_base_dir"] = base_dir
    plot = ProfilePlot(cfg)
    try:
        return plot.save([outputs] if isinstance(outputs, (str, Path)) else outputs)
    finally:
        plot.close()
