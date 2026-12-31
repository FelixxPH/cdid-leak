"""Pure-stdlib drone-grade visual tracker for ActiveTrack-style autofocus and orbit."""

from __future__ import annotations

from typing import Any

_GRID_OFFSETS = (-6, -3, 0, 3, 6)
_GRID_SIDE = len(_GRID_OFFSETS)
_HIST_BINS = 64  # 4x4x4 RGB quantized histogram
_MAX_LOST_FRAMES = 50
_COAST_FRAMES = 10
_MAX_KEYFRAMES = 3


def _clamp(val: float, lo: float, hi: float) -> float:
    return lo if val < lo else (hi if val > hi else val)


def _hist_l1(h1: list[float], h2: list[float]) -> float:
    total = 0.0
    for a, b in zip(h1, h2):
        total += abs(a - b)
    return total * 0.5  # normalized to [0, 1]


class _PatchSignature:
    __slots__ = ("rgb", "grad", "hist")

    def __init__(
        self,
        rgb: list[tuple[float, float, float]],
        grad: list[float],
        hist: list[float],
    ) -> None:
        self.rgb = rgb
        self.grad = grad
        self.hist = hist


class VisualTargetTracker:
    """Tracks a locked 2D screen target using multi-feature matching, scale adaptation, and coasting."""

    def __init__(self) -> None:
        self.locked = False
        self.tx = 0.5
        self.ty = 0.5
        self.bw = 0.14
        self.bh = 0.16
        self.scale = 1.0
        self.confidence = 0.0
        self.state = "idle"  # idle | locked | coasting | searching
        self._template: _PatchSignature | None = None
        self._anchor_template: _PatchSignature | None = None
        self._keyframes: list[_PatchSignature] = []
        self._bg_hist: list[float] | None = None
        self._fg_bg_sep = 0.0
        self._tpl_dims: tuple[int, int] | None = None
        self._lost_frames = 0
        self._frame_count = 0
        self._vx = 0.0
        self._vy = 0.0

    @property
    def vx(self) -> float:
        return self._vx

    @property
    def vy(self) -> float:
        return self._vy

    def unlock(self) -> None:
        self.locked = False
        self.confidence = 0.0
        self.scale = 1.0
        self.bw = 0.14
        self.bh = 0.16
        self.state = "idle"
        self._template = None
        self._anchor_template = None
        self._keyframes.clear()
        self._bg_hist = None
        self._fg_bg_sep = 0.0
        self._tpl_dims = None
        self._lost_frames = 0
        self._frame_count = 0
        self._vx = 0.0
        self._vy = 0.0

    def _compute_scaled_offsets(self, scale: float) -> tuple[int, ...]:
        s = _clamp(scale, 0.65, 1.85)
        out: list[int] = []
        for o in _GRID_OFFSETS:
            if o == 0:
                out.append(0)
            else:
                v = int(round(o * s))
                if v == 0:
                    v = 1 if o > 0 else -1
                out.append(v)
        return tuple(out)

    def _local_contrast(self, width: int, height: int, rgb: bytes, cx: int, cy: int) -> float:
        stride = width * 3
        max_x = width - 1
        max_y = height - 1
        lumas: list[float] = []
        for oy in (-6, -3, 0, 3, 6):
            py = cy + oy
            if py < 0:
                py = 0
            elif py > max_y:
                py = max_y
            row_off = py * stride
            for ox in (-6, -3, 0, 3, 6):
                px = cx + ox
                if px < 0:
                    px = 0
                elif px > max_x:
                    px = max_x
                i = row_off + px * 3
                lumas.append(0.299 * rgb[i] + 0.587 * rgb[i + 1] + 0.114 * rgb[i + 2])
        mean_l = sum(lumas) / len(lumas)
        return sum(abs(v - mean_l) for v in lumas) / len(lumas)

    def _estimate_box(
        self,
        width: int,
        height: int,
        rgb: bytes,
        cx: int,
        cy: int,
    ) -> tuple[float, float]:
        stride = width * 3
        max_x = width - 1
        max_y = height - 1

        cr = cg = cb = 0.0
        cnt = 0
        for oy in (-2, 0, 2):
            py = max(0, min(max_y, cy + oy))
            row_off = py * stride
            for ox in (-2, 0, 2):
                px = max(0, min(max_x, cx + ox))
                i = row_off + px * 3
                cr += rgb[i]
                cg += rgb[i + 1]
                cb += rgb[i + 2]
                cnt += 1
        cr /= cnt
        cg /= cnt
        cb /= cnt

        thresh = 62.0
        max_rx = max(6, int(width * 0.21))
        max_ry = max(6, int(height * 0.21))

        def _march(dx: int, dy: int, limit: int) -> int:
            dist = 3
            while dist < limit:
                px = cx + dx * dist
                py = cy + dy * dist
                if px < 1 or px >= max_x or py < 1 or py >= max_y:
                    break
                i = py * stride + px * 3
                diff = abs(rgb[i] - cr) + abs(rgb[i + 1] - cg) + abs(rgb[i + 2] - cb)
                if diff > thresh:
                    break
                dist += 2
            return dist

        left = _march(-1, 0, max_rx)
        right = _march(1, 0, max_rx)
        up = _march(0, -1, max_ry)
        down = _march(0, 1, max_ry)

        est_w = (left + right) / max(1.0, float(width))
        est_h = (up + down) / max(1.0, float(height))
        return (_clamp(est_w, 0.08, 0.42), _clamp(est_h, 0.08, 0.42))

    def _sample_signature(
        self,
        width: int,
        height: int,
        rgb: bytes,
        cx: int,
        cy: int,
        scale: float | None = None,
    ) -> _PatchSignature:
        offsets = self._compute_scaled_offsets(self.scale if scale is None else scale)
        stride = width * 3
        max_x = width - 1
        max_y = height - 1
        samples: list[tuple[float, float, float]] = []
        lumas: list[float] = []
        hist = [0.0] * _HIST_BINS

        for oy in offsets:
            py = cy + oy
            if py < 0:
                py = 0
            elif py > max_y:
                py = max_y
            row_off = py * stride
            for ox in offsets:
                px = cx + ox
                if px < 0:
                    px = 0
                elif px > max_x:
                    px = max_x
                i = row_off + px * 3
                r = rgb[i]
                g = rgb[i + 1]
                b = rgb[i + 2]
                samples.append((float(r), float(g), float(b)))
                lumas.append(0.299 * r + 0.587 * g + 0.114 * b)
                bin_idx = ((r >> 6) << 4) | ((g >> 6) << 2) | (b >> 6)
                hist[bin_idx] += 1.0

        inv_n = 1.0 / len(samples)
        for i in range(_HIST_BINS):
            hist[i] *= inv_n

        grad: list[float] = []
        for r_i in range(_GRID_SIDE):
            row = r_i * _GRID_SIDE
            for c_i in range(_GRID_SIDE):
                gx = (
                    lumas[row + min(_GRID_SIDE - 1, c_i + 1)]
                    - lumas[row + max(0, c_i - 1)]
                )
                gy = (
                    lumas[min(_GRID_SIDE - 1, r_i + 1) * _GRID_SIDE + c_i]
                    - lumas[max(0, r_i - 1) * _GRID_SIDE + c_i]
                )
                grad.append(abs(gx) + abs(gy))

        return _PatchSignature(samples, grad, hist)

    def _sample_bg_ring_hist(
        self,
        width: int,
        height: int,
        rgb: bytes,
        cx: int,
        cy: int,
    ) -> list[float]:
        stride = width * 3
        max_x = width - 1
        max_y = height - 1
        rx = max(10, int(round(self.bw * width * 0.90)))
        ry = max(10, int(round(self.bh * height * 0.90)))
        hist = [0.0] * _HIST_BINS
        cnt = 0.0
        for oy in (-ry, -ry // 2, 0, ry // 2, ry):
            for ox in (-rx, -rx // 2, 0, rx // 2, rx):
                if abs(ox) < rx and abs(oy) < ry:
                    continue
                px = cx + ox
                py = cy + oy
                if px < 0:
                    px = 0
                elif px > max_x:
                    px = max_x
                if py < 0:
                    py = 0
                elif py > max_y:
                    py = max_y
                i = py * stride + px * 3
                bin_idx = ((rgb[i] >> 6) << 4) | ((rgb[i + 1] >> 6) << 2) | (rgb[i + 2] >> 6)
                hist[bin_idx] += 1.0
                cnt += 1.0
        if cnt > 0.0:
            inv_c = 1.0 / cnt
            for i in range(_HIST_BINS):
                hist[i] *= inv_c
        return hist

    def _sig_err(
        self,
        cand: _PatchSignature,
        tpl: _PatchSignature,
    ) -> float:
        n = len(tpl.rgb)
        if n == 0:
            return 999.0

        mr = mg = mb = 0.0
        tmr = tmg = tmb = 0.0
        raw_sad = 0.0
        grad_sad = 0.0
        c_rgb = cand.rgb
        t_rgb = tpl.rgb
        c_grad = cand.grad
        t_grad = tpl.grad

        for i in range(n):
            r, g, b = c_rgb[i]
            tr, tg, tb = t_rgb[i]
            mr += r
            mg += g
            mb += b
            tmr += tr
            tmg += tg
            tmb += tb
            raw_sad += abs(r - tr) + abs(g - tg) + abs(b - tb)
            grad_sad += abs(c_grad[i] - t_grad[i])

        inv_n = 1.0 / n
        mr *= inv_n
        mg *= inv_n
        mb *= inv_n
        tmr *= inv_n
        tmg *= inv_n
        tmb *= inv_n

        zm_sad = 0.0
        for i in range(n):
            r, g, b = c_rgb[i]
            tr, tg, tb = t_rgb[i]
            zm_sad += (
                abs((r - mr) - (tr - tmr))
                + abs((g - mg) - (tg - tmg))
                + abs((b - mb) - (tb - tmb))
            )

        denom = n * 3.0
        zm_norm = zm_sad / denom
        raw_norm = raw_sad / denom
        grad_norm = grad_sad / (n * 2.0)
        raw_hist_l1 = _hist_l1(cand.hist, tpl.hist)
        hist_dist = raw_hist_l1 * 70.0

        # Penalize flat/blank patches when tracking a textured subject (catches occlusion immediately).
        cand_var = 0.0
        tpl_var = 0.0
        for i in range(n):
            r, g, b = c_rgb[i]
            tr, tg, tb = t_rgb[i]
            cand_var += abs(r - mr) + abs(g - mg) + abs(b - mb)
            tpl_var += abs(tr - tmr) + abs(tg - tmg) + abs(tb - tmb)
        cand_var /= denom
        tpl_var /= denom
        flat_penalty = 0.0
        if tpl_var > 4.0 and cand_var < tpl_var * 0.25:
            flat_penalty = 45.0 * (1.0 - cand_var / max(1.0, tpl_var))
        elif raw_hist_l1 >= 0.85 and raw_norm >= 70.0:
            # Totally disjoint color distribution + large RGB shift = occlusion or background.
            flat_penalty = 32.0

        return 0.40 * zm_norm + 0.28 * raw_norm + 0.16 * grad_norm + 0.16 * hist_dist + flat_penalty

    def _patch_err(
        self,
        width: int,
        height: int,
        rgb: bytes,
        cx: int,
        cy: int,
        scale: float | None = None,
    ) -> float:
        tpl = self._template
        if tpl is None:
            return 999.0
        cand = self._sample_signature(width, height, rgb, cx, cy, scale=scale)
        best = self._sig_err(cand, tpl)

        anchor = self._anchor_template
        if anchor is not None:
            a_err = self._sig_err(cand, anchor) * 1.06
            if a_err < best:
                best = a_err

        for kf in self._keyframes:
            k_err = self._sig_err(cand, kf) * 1.08
            if k_err < best:
                best = k_err

        # Background-distractor penalty only when foreground and background are distinct.
        bg_hist = self._bg_hist
        if bg_hist is not None and self._fg_bg_sep >= 0.30:
            d_fg = _hist_l1(cand.hist, tpl.hist)
            d_bg = _hist_l1(cand.hist, bg_hist)
            if d_bg + 0.12 < d_fg:
                best += (d_fg - d_bg) * 28.0

        return best

    def _maybe_add_keyframe(self, fresh: _PatchSignature) -> None:
        if not self._keyframes:
            self._keyframes.append(fresh)
            return
        min_diff = min(_hist_l1(fresh.hist, kf.hist) for kf in self._keyframes)
        anchor = self._anchor_template
        if anchor is not None:
            min_diff = min(min_diff, _hist_l1(fresh.hist, anchor.hist))
        if min_diff >= 0.22:
            if len(self._keyframes) >= _MAX_KEYFRAMES:
                self._keyframes.pop(0)
            self._keyframes.append(fresh)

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

        # Smart subject snap for default center lock only when center looks like empty background.
        if abs(nx - 0.5) < 1e-4 and abs(ny - 0.5) < 1e-4:
            center_c = self._local_contrast(width, height, rgb, cx, cy)
            if center_c < 6.0:
                stride = width * 3
                ci = cy * stride + cx * 3
                cr, cg, cb = rgb[ci], rgb[ci + 1], rgb[ci + 2]
                bg_pts = (
                    (2, 2),
                    (width - 3, 2),
                    (2, height - 3),
                    (width - 3, height - 3),
                )
                br = sum(rgb[py * stride + px * 3] for px, py in bg_pts) * 0.25
                bg = sum(rgb[py * stride + px * 3 + 1] for px, py in bg_pts) * 0.25
                bb = sum(rgb[py * stride + px * 3 + 2] for px, py in bg_pts) * 0.25
                if (abs(cr - br) + abs(cg - bg) + abs(cb - bb)) < 35.0:
                    best_c = center_c
                    best_pt = (cx, cy)
                    rad_x = max(4, int(width * 0.12))
                    rad_y = max(4, int(height * 0.12))
                    for py in range(max(7, cy - rad_y), min(height - 8, cy + rad_y + 1), 3):
                        for px in range(max(7, cx - rad_x), min(width - 8, cx + rad_x + 1), 3):
                            c = self._local_contrast(width, height, rgb, px, py)
                            if c > best_c:
                                best_c = c
                                best_pt = (px, py)
                    if best_c > max(12.0, center_c * 2.2):
                        cx, cy = best_pt
                        nx = cx / max(1, width - 1)
                        ny = cy / max(1, height - 1)

        self.scale = 1.0
        self.bw, self.bh = self._estimate_box(width, height, rgb, cx, cy)
        sig = self._sample_signature(width, height, rgb, cx, cy, scale=1.0)
        bg_hist = self._sample_bg_ring_hist(width, height, rgb, cx, cy)

        self._template = _PatchSignature(list(sig.rgb), list(sig.grad), list(sig.hist))
        self._anchor_template = _PatchSignature(list(sig.rgb), list(sig.grad), list(sig.hist))
        self._keyframes = []
        self._bg_hist = bg_hist
        self._fg_bg_sep = _hist_l1(sig.hist, bg_hist)
        self._tpl_dims = (width, height)
        self.tx = nx
        self.ty = ny
        self.confidence = 1.0
        self.locked = True
        self.state = "locked"
        self._lost_frames = 0
        self._frame_count = 0
        self._vx = 0.0
        self._vy = 0.0
        return True

    def update_rgb(self, width: int, height: int, rgb: bytes) -> tuple[float, float, float, bool]:
        """Return (err_x, err_y, confidence, active_lock) from center (0.5, 0.5)."""
        if not self.locked or self._template is None:
            return (0.0, 0.0, 0.0, False)
        if width < 32 or height < 24 or len(rgb) < width * height * 3:
            return (0.0, 0.0, self.confidence, True)

        self._frame_count += 1
        pred_nx = _clamp(self.tx + self._vx * 0.6, 0.05, 0.95)
        pred_ny = _clamp(self.ty + self._vy * 0.6, 0.05, 0.95)
        cur_x = int(round(pred_nx * (width - 1)))
        cur_y = int(round(pred_ny * (height - 1)))
        margin = max(7, int(round(6 * self.scale)) + 1)
        margin = min(margin, min(width, height) // 4)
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

        # During occlusion recovery, probe screen center and periodically scan full frame.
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
            if self._lost_frames % 3 == 0:
                for cy in range(margin, max_sy + 1, 8):
                    for cx in range(margin, max_sx + 1, 8):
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

        conf = _clamp(1.0 - best_err / 88.0, 0.0, 1.0)
        self.confidence = conf
        if conf < 0.22:
            self._lost_frames += 1
            self._vx *= 0.78
            self._vy *= 0.78
            if self._lost_frames <= _COAST_FRAMES:
                self.state = "coasting"
                self.tx = _clamp(self.tx + self._vx * 0.55, 0.05, 0.95)
                self.ty = _clamp(self.ty + self._vy * 0.55, 0.05, 0.95)
                return (self.tx - 0.5, self.ty - 0.5, conf, True)
            self.state = "searching"
            if self._lost_frames >= _MAX_LOST_FRAMES:
                self.unlock()
                return (0.0, 0.0, conf, False)
            return (0.0, 0.0, conf, True)

        # Pass 3: lightweight multi-scale adaptation every 2nd locked frame.
        if conf >= 0.45 and (self._frame_count % 2 == 0):
            cur_scale = self.scale
            best_scale = cur_scale
            best_s_err = best_err
            for factor in (0.92, 1.08):
                cand_scale = _clamp(cur_scale * factor, 0.65, 1.85)
                if abs(cand_scale - cur_scale) < 0.01:
                    continue
                s_err = self._patch_err(width, height, rgb, best_x, best_y, scale=cand_scale)
                if s_err < best_s_err * 0.97:
                    best_s_err = s_err
                    best_scale = cand_scale
            if best_scale != cur_scale:
                ratio = best_scale / cur_scale
                self.scale = best_scale
                self.bw = _clamp(self.bw * ratio, 0.08, 0.42)
                self.bh = _clamp(self.bh * ratio, 0.08, 0.42)

        self._lost_frames = 0
        self.state = "locked"
        found_nx = best_x / max(1, width - 1)
        found_ny = best_y / max(1, height - 1)
        self._vx = 0.52 * self._vx + 0.48 * (found_nx - self.tx)
        self._vy = 0.52 * self._vy + 0.48 * (found_ny - self.ty)
        self.tx = self.tx + 0.74 * (found_nx - self.tx)
        self.ty = self.ty + 0.74 * (found_ny - self.ty)

        # Adapt live template and keyframe bank only when high confidence.
        if conf >= 0.65 and self._template is not None:
            fresh = self._sample_signature(width, height, rgb, best_x, best_y)
            tpl = self._template
            tpl.rgb = [
                (
                    tr + 0.06 * (fr - tr),
                    tg + 0.06 * (fg - tg),
                    tb + 0.06 * (fb - tb),
                )
                for (tr, tg, tb), (fr, fg, fb) in zip(tpl.rgb, fresh.rgb)
            ]
            tpl.grad = [tg + 0.06 * (fg - tg) for tg, fg in zip(tpl.grad, fresh.grad)]
            tpl.hist = [th + 0.05 * (fh - th) for th, fh in zip(tpl.hist, fresh.hist)]
            if conf >= 0.72:
                self._maybe_add_keyframe(fresh)

        return (self.tx - 0.5, self.ty - 0.5, conf, True)

    def snapshot(self) -> dict[str, Any]:
        return {
            "locked": self.locked,
            "x": round(self.tx, 3),
            "y": round(self.ty, 3),
            "conf": round(self.confidence, 2),
            "w": round(self.bw, 3),
            "h": round(self.bh, 3),
            "vx": round(self._vx, 4),
            "vy": round(self._vy, 4),
            "state": self.state,
        }
