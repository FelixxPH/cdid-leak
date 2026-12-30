"""Pure-stdlib visual template tracker for ActiveTrack-style subject lock and orbit."""

from __future__ import annotations

from typing import Any

_GRID_OFFSETS = (-6, -4, -2, 0, 2, 4, 6)
_MAX_LOST_FRAMES = 30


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
        self._anchor_template: list[tuple[float, float, float]] | None = None
        self._tpl_dims: tuple[int, int] | None = None
        self._lost_frames = 0
        self._vx = 0.0
        self._vy = 0.0

    def unlock(self) -> None:
        self.locked = False
        self.confidence = 0.0
        self._template = None
        self._anchor_template = None
        self._tpl_dims = None
        self._lost_frames = 0
        self._vx = 0.0
        self._vy = 0.0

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

    def _patch_err_for(
        self,
        width: int,
        height: int,
        rgb: bytes,
        cx: int,
        cy: int,
        tpl: list[tuple[float, float, float]],
    ) -> float:
        stride = width * 3
        max_x = width - 1
        max_y = height - 1
        n = len(tpl)
        if n == 0:
            return 999.0

        patch_r: list[float] = []
        patch_g: list[float] = []
        patch_b: list[float] = []
        mr = 0.0
        mg = 0.0
        mb = 0.0
        tmr = 0.0
        tmg = 0.0
        tmb = 0.0
        raw_sad = 0.0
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
                r = float(rgb[i])
                g = float(rgb[i + 1])
                b = float(rgb[i + 2])
                tr, tg, tb = tpl[idx]
                patch_r.append(r)
                patch_g.append(g)
                patch_b.append(b)
                mr += r
                mg += g
                mb += b
                tmr += tr
                tmg += tg
                tmb += tb
                raw_sad += abs(r - tr) + abs(g - tg) + abs(b - tb)
                idx += 1

        inv_n = 1.0 / n
        mr *= inv_n
        mg *= inv_n
        mb *= inv_n
        tmr *= inv_n
        tmg *= inv_n
        tmb *= inv_n

        zm_sad = 0.0
        for i in range(n):
            tr, tg, tb = tpl[i]
            zm_sad += (
                abs((patch_r[i] - mr) - (tr - tmr))
                + abs((patch_g[i] - mg) - (tg - tmg))
                + abs((patch_b[i] - mb) - (tb - tmb))
            )

        denom = n * 3.0
        return 0.72 * (zm_sad / denom) + 0.28 * (raw_sad / denom)

    def _patch_err(self, width: int, height: int, rgb: bytes, cx: int, cy: int) -> float:
        tpl = self._template
        if tpl is None:
            return 999.0
        live_err = self._patch_err_for(width, height, rgb, cx, cy, tpl)
        anchor = self._anchor_template
        if anchor is None:
            return live_err
        anchor_err = self._patch_err_for(width, height, rgb, cx, cy, anchor)
        return min(live_err, anchor_err * 1.08)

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
        patch = self._sample_patch(width, height, rgb, cx, cy)
        self._template = list(patch)
        self._anchor_template = list(patch)
        self._tpl_dims = (width, height)
        self.tx = nx
        self.ty = ny
        self.confidence = 1.0
        self.locked = True
        self._lost_frames = 0
        self._vx = 0.0
        self._vy = 0.0
        return True

    def update_rgb(self, width: int, height: int, rgb: bytes) -> tuple[float, float, float, bool]:
        """Return (err_x, err_y, confidence, active_lock) from center (0.5, 0.5)."""
        if not self.locked or self._template is None:
            return (0.0, 0.0, 0.0, False)
        if width < 32 or height < 24 or len(rgb) < width * height * 3:
            return (0.0, 0.0, self.confidence, True)

        pred_nx = _clamp(self.tx + self._vx * 0.5, 0.05, 0.95)
        pred_ny = _clamp(self.ty + self._vy * 0.5, 0.05, 0.95)
        cur_x = int(round(pred_nx * (width - 1)))
        cur_y = int(round(pred_ny * (height - 1)))
        margin = 7
        max_sx = width - 1 - margin
        max_sy = height - 1 - margin

        if self._lost_frames == 0:
            radius = 24
            step = 3
        else:
            radius = min(max(width, height) // 2, 28 + self._lost_frames * 6)
            step = 5 if radius > 52 else 4

        # Pass 1: coarse search around predicted position
        best_x = max(margin, min(max_sx, cur_x))
        best_y = max(margin, min(max_sy, cur_y))
        best_err = self._patch_err(width, height, rgb, best_x, best_y)

        x_lo = max(margin, cur_x - radius)
        x_hi = min(max_sx, cur_x + radius)
        y_lo = max(margin, cur_y - radius)
        y_hi = min(max_sy, cur_y + radius)
        for cy in range(y_lo, y_hi + 1, step):
            for cx in range(x_lo, x_hi + 1, step):
                err = self._patch_err(width, height, rgb, cx, cy)
                if err < best_err:
                    best_err = err
                    best_x = cx
                    best_y = cy

        # During occlusion recovery, also probe screen center in case subject returned there.
        if self._lost_frames > 0:
            mid_x = max(margin, min(max_sx, width // 2))
            mid_y = max(margin, min(max_sy, height // 2))
            if abs(mid_x - cur_x) > radius or abs(mid_y - cur_y) > radius:
                for cy in range(max(margin, mid_y - 16), min(max_sy, mid_y + 16) + 1, step):
                    for cx in range(max(margin, mid_x - 16), min(max_sx, mid_x + 16) + 1, step):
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

        conf = _clamp(1.0 - best_err / 95.0, 0.0, 1.0)
        self.confidence = conf
        if conf < 0.20:
            self._lost_frames += 1
            self._vx *= 0.65
            self._vy *= 0.65
            if self._lost_frames >= _MAX_LOST_FRAMES:
                self.unlock()
                return (0.0, 0.0, conf, False)
            return (0.0, 0.0, conf, True)

        self._lost_frames = 0
        found_nx = best_x / max(1, width - 1)
        found_ny = best_y / max(1, height - 1)
        self._vx = 0.5 * self._vx + 0.5 * (found_nx - self.tx)
        self._vy = 0.5 * self._vy + 0.5 * (found_ny - self.ty)
        self.tx = self.tx + 0.72 * (found_nx - self.tx)
        self.ty = self.ty + 0.72 * (found_ny - self.ty)

        # Slowly adapt live template only when high-confidence, keeping anchor intact against drift.
        if conf >= 0.65 and self._template is not None:
            fresh = self._sample_patch(width, height, rgb, best_x, best_y)
            self._template = [
                (
                    tr + 0.06 * (fr - tr),
                    tg + 0.06 * (fg - tg),
                    tb + 0.06 * (fb - tb),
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
