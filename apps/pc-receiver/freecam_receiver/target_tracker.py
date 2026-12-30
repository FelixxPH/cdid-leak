"""Pure-stdlib visual template tracker for ActiveTrack-style subject lock and orbit."""

from __future__ import annotations

from typing import Any

_GRID_OFFSETS = (-6, -4, -2, 0, 2, 4, 6)


def _clamp(val: float, lo: float, hi: float) -> float:
    return lo if val < lo else (hi if val > hi else val)


class VisualTargetTracker:
    """Tracks a locked 2D screen target across low-res RGB frames using coarse-to-fine SAD."""

    def __init__(self) -> None:
        self.locked = False
        self.tx = 0.5
        self.ty = 0.5
        self.confidence = 0.0
        self._template: list[tuple[float, float, float]] | None = None
        self._tpl_dims: tuple[int, int] | None = None
        self._lost_frames = 0

    def unlock(self) -> None:
        self.locked = False
        self.confidence = 0.0
        self._template = None
        self._tpl_dims = None
        self._lost_frames = 0

    def _sample_patch(self, width: int, height: int, rgb: bytes, cx: int, cy: int) -> list[tuple[float, float, float]]:
        stride = width * 3
        max_x = width - 1
        max_y = height - 1
        samples: list[tuple[float, float, float]] = []
        for oy in _GRID_OFFSETS:
            py = cy + oy
            if py < 0:
                py = 0
            elif py > max_y:
                py = max_y
            row_off = py * stride
            for ox in _GRID_OFFSETS:
                px = cx + ox
                if px < 0:
                    px = 0
                elif px > max_x:
                    px = max_x
                i = row_off + px * 3
                samples.append((float(rgb[i]), float(rgb[i + 1]), float(rgb[i + 2])))
        return samples

    def _patch_err(self, width: int, height: int, rgb: bytes, cx: int, cy: int) -> float:
        tpl = self._template
        if tpl is None:
            return 999.0
        stride = width * 3
        max_x = width - 1
        max_y = height - 1
        total = 0.0
        idx = 0
        for oy in _GRID_OFFSETS:
            py = cy + oy
            if py < 0:
                py = 0
            elif py > max_y:
                py = max_y
            row_off = py * stride
            for ox in _GRID_OFFSETS:
                px = cx + ox
                if px < 0:
                    px = 0
                elif px > max_x:
                    px = max_x
                i = row_off + px * 3
                tr, tg, tb = tpl[idx]
                total += abs(rgb[i] - tr) + abs(rgb[i + 1] - tg) + abs(rgb[i + 2] - tb)
                idx += 1
        return total / (len(tpl) * 3.0)

    def lock_on_rgb(
        self,
        width: int,
        height: int,
        rgb: bytes,
        nx: float = 0.5,
        ny: float = 0.5,
    ) -> bool:
        if width < 32 or height < 24 or len(rgb) < width * height * 3:
            return False
        nx = _clamp(float(nx), 0.12, 0.88)
        ny = _clamp(float(ny), 0.12, 0.88)
        cx = int(round(nx * (width - 1)))
        cy = int(round(ny * (height - 1)))
        self._template = self._sample_patch(width, height, rgb, cx, cy)
        self._tpl_dims = (width, height)
        self.tx = nx
        self.ty = ny
        self.confidence = 1.0
        self.locked = True
        self._lost_frames = 0
        return True

    def update_rgb(self, width: int, height: int, rgb: bytes) -> tuple[float, float, float, bool]:
        """Return (err_x, err_y, confidence, active_lock) from center (0.5, 0.5)."""
        if not self.locked or self._template is None:
            return (0.0, 0.0, 0.0, False)
        if width < 32 or height < 24 or len(rgb) < width * height * 3:
            return (0.0, 0.0, self.confidence, True)

        cur_x = int(round(self.tx * (width - 1)))
        cur_y = int(round(self.ty * (height - 1)))
        margin = 7
        max_sx = width - 1 - margin
        max_sy = height - 1 - margin
        radius = 18

        # Pass 1: coarse search (step 3)
        best_x = max(margin, min(max_sx, cur_x))
        best_y = max(margin, min(max_sy, cur_y))
        best_err = self._patch_err(width, height, rgb, best_x, best_y)

        x_lo = max(margin, cur_x - radius)
        x_hi = min(max_sx, cur_x + radius)
        y_lo = max(margin, cur_y - radius)
        y_hi = min(max_sy, cur_y + radius)
        for cy in range(y_lo, y_hi + 1, 3):
            for cx in range(x_lo, x_hi + 1, 3):
                err = self._patch_err(width, height, rgb, cx, cy)
                if err < best_err:
                    best_err = err
                    best_x = cx
                    best_y = cy

        # Pass 2: fine refinement (+-2, step 1)
        fx_lo = max(margin, best_x - 2)
        fx_hi = min(max_sx, best_x + 2)
        fy_lo = max(margin, best_y - 2)
        fy_hi = min(max_sy, best_y + 2)
        for cy in range(fy_lo, fy_hi + 1):
            for cx in range(fx_lo, fx_hi + 1):
                err = self._patch_err(width, height, rgb, cx, cy)
                if err < best_err:
                    best_err = err
                    best_x = cx
                    best_y = cy

        conf = _clamp(1.0 - best_err / 110.0, 0.0, 1.0)
        self.confidence = conf
        if conf < 0.22:
            self._lost_frames += 1
            if self._lost_frames >= 6:
                self.unlock()
                return (0.0, 0.0, conf, False)
            return (0.0, 0.0, conf, True)

        self._lost_frames = 0
        found_nx = best_x / max(1, width - 1)
        found_ny = best_y / max(1, height - 1)
        self.tx = self.tx + 0.65 * (found_nx - self.tx)
        self.ty = self.ty + 0.65 * (found_ny - self.ty)

        # Slowly adapt template so 360-degree orbiting follows changing angles cleanly.
        if conf >= 0.58 and self._template is not None:
            fresh = self._sample_patch(width, height, rgb, best_x, best_y)
            self._template = [
                (
                    tr + 0.08 * (fr - tr),
                    tg + 0.08 * (fg - tg),
                    tb + 0.08 * (fb - tb),
                )
                for (tr, tg, tb), (fr, fg, fb) in zip(self._template, fresh)
            ]

        return (self.tx - 0.5, self.ty - 0.5, conf, True)

    def snapshot(self) -> dict[str, Any]:
        return {
            "locked": self.locked,
            "x": round(self.tx, 3),
            "y": round(self.ty, 3),
            "conf": round(self.confidence, 2),
        }
