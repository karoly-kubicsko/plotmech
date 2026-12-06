"""Automatic label placement.

Every stationary point owns up to two *blocks* of text: one above and one
below its bar.  A block is a vertical stack of labels (e.g. energy value and
name).  Offsets are expressed in typographic points relative to the bar
centre, therefore the layout is independent of the energy scale.

The solver works in display space and iterates three rules until no
overlap is left (or an iteration limit is hit):

1. A block that overlaps the bar of another point is flipped to the other
   side of its own bar (once); if it is already flipped it is pushed past
   the obstacle.
2. Two overlapping blocks are separated vertically.  Blocks may only move
   *away* from their own bar, so the upper one moves up if it sits above
   its bar, otherwise the lower one moves down if it hangs below its bar.
3. If neither may move (a label hanging below a higher bar collides with a
   label sitting on a lower bar - the "sandwich" case) one of the blocks is
   flipped to the outer side.

Labels with a user-fixed position (``name_position``/``energy_position`` on
the point) are never flipped; user ``offset`` nudges are applied on top of
the computed position.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from matplotlib.text import Annotation
from matplotlib.transforms import Bbox

PX_PAD = 1.0  # extra clearance in pixels when testing overlaps


@dataclass
class Label:
    artist: Annotation
    kind: str                         # "energy" | "name"
    nudge: tuple[float, float] = (0.0, 0.0)
    locked: bool = False              # side fixed by the user


@dataclass
class Block:
    point_key: tuple[int, int]
    xy: tuple[float, float]
    side: str                         # "above" | "below"
    labels: list[Label] = field(default_factory=list)
    push: float = 0.0                 # extra distance from the bar, points
    flipped: bool = False

    @property
    def locked(self) -> bool:
        return any(lab.locked for lab in self.labels)


class LabelLayout:
    def __init__(self, ax, pad: float, gap: float):
        self.ax = ax
        self.fig = ax.figure
        self.pad = pad
        self.gap = gap
        self.blocks: list[Block] = []
        self.obstacles: list[tuple[tuple[int, int] | None, callable]] = []

    # -- construction -----------------------------------------------------
    def add_label(self, point_key, xy, side, label: Label):
        for b in self.blocks:
            if b.point_key == point_key and b.side == side:
                b.labels.append(label)
                return
        self.blocks.append(Block(point_key, xy, side, [label]))

    def add_obstacle(self, owner, bbox_fn):
        """*bbox_fn(renderer)* returns a display-space Bbox; *owner* is a point key or None."""
        self.obstacles.append((owner, bbox_fn))

    # -- geometry ---------------------------------------------------------
    def _px_to_pt(self, px: float) -> float:
        return px * 72.0 / self.fig.dpi

    def _place(self, block: Block, renderer):
        sign = 1.0 if block.side == "above" else -1.0
        cum = self.pad + block.push
        # reading order is always name over value: outward from the bar that is
        # [energy, name] above the bar and [name, energy] below it
        rank = {"energy": 0, "name": 1} if sign > 0 else {"name": 0, "energy": 1}
        block.labels.sort(key=lambda lab: rank.get(lab.kind, 2))
        for lab in block.labels:
            lab.artist.set_va("bottom" if sign > 0 else "top")
            lab.artist.xyann = (lab.nudge[0], sign * cum + lab.nudge[1])
            h = self._px_to_pt(lab.artist.get_window_extent(renderer).height)
            cum += h + self.gap

    def place_all(self, renderer):
        for b in self.blocks:
            self._place(b, renderer)

    def _bbox(self, block: Block, renderer) -> Bbox:
        return Bbox.union([lab.artist.get_window_extent(renderer) for lab in block.labels])

    @staticmethod
    def _overlap(a: Bbox, b: Bbox) -> bool:
        return (a.x0 < b.x1 - PX_PAD and b.x0 < a.x1 - PX_PAD and
                a.y0 < b.y1 - PX_PAD and b.y0 < a.y1 - PX_PAD)

    def _flip(self, block: Block):
        new_side = "below" if block.side == "above" else "above"
        for other in self.blocks:
            if other is not block and other.point_key == block.point_key and other.side == new_side:
                other.labels.extend(block.labels)   # flipped labels go outermost
                other.flipped = True
                block.labels = []
                return
        block.side = new_side
        block.push = 0.0
        block.flipped = True

    # -- solver -----------------------------------------------------------
    def reset(self):
        """Restore the initial (pre-solver) configuration."""
        if not hasattr(self, "_initial"):
            self._initial = [(b.point_key, b.xy, b.side, list(b.labels)) for b in self.blocks]
        self.blocks = [Block(k, xy, side, list(labels)) for k, xy, side, labels in self._initial]

    def solve(self, renderer, max_iter: int = 200):
        self.reset()
        self.place_all(renderer)
        for _ in range(max_iter):
            self.blocks = [b for b in self.blocks if b.labels]
            if not self._step(renderer):
                break
            self.place_all(renderer)
        self.blocks = [b for b in self.blocks if b.labels]

    def _step(self, renderer) -> bool:
        to_pt = self._px_to_pt
        boxes = {id(b): self._bbox(b, renderer) for b in self.blocks}
        obstacles = [(owner, fn(renderer)) for owner, fn in self.obstacles]

        # rule 1: blocks vs. bars/fixed artists of other points
        for b in self.blocks:
            bb = boxes[id(b)]
            for owner, ob in obstacles:
                if owner == b.point_key or not self._overlap(bb, ob):
                    continue
                if not b.flipped and not b.locked:
                    self._flip(b)
                elif b.side == "above":
                    b.push += to_pt(ob.y1 - bb.y0) + 1.0
                else:
                    b.push += to_pt(bb.y1 - ob.y0) + 1.0
                return True

        # rules 2 and 3: block vs. block
        for i, a in enumerate(self.blocks):
            for b in self.blocks[i + 1:]:
                ba, bb = boxes[id(a)], boxes[id(b)]
                if not self._overlap(ba, bb):
                    continue
                upper, lower = (a, b) if (ba.y0 + ba.y1) >= (bb.y0 + bb.y1) else (b, a)
                bu, bl = boxes[id(upper)], boxes[id(lower)]
                overlap = to_pt(bl.y1 - bu.y0) + 1.0
                if upper.side == "above":
                    upper.push += overlap
                elif lower.side == "below":
                    lower.push += overlap
                elif not upper.flipped and not upper.locked:
                    self._flip(upper)
                elif not lower.flipped and not lower.locked:
                    self._flip(lower)
                else:   # no admissible move left: leave it to a manual offset
                    continue
                return True
        return False

    def extents(self, renderer) -> list[Bbox]:
        return [self._bbox(b, renderer) for b in self.blocks]
