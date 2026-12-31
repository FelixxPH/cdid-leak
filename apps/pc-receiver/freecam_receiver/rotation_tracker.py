"""Visual + kinematic in-game camera rotation detector (pure Python stdlib)."""

from __future__ import annotations

import math
from typing import Any

HFOV_DEG = 70.0
VFOV_DEG = 44.0


def _clamp(val: float, lo: float, hi: float) -> float:
    return lo if val < lo else (hi if val > hi else val)


def _wrap_deg(angle: float) -> float:
    return ((angle + 180.0) % 360.0) - 180.0


def _best_1d_shift(prev: list[float], curr: list[float], max_shift: int = 10) -> tuple[float, float]:
    """Return (subpixel_shift, confidence) aligning prev -> curr by minimizing SAD."""
    n = len(prev)
    if n < 24 or len(curr) != n:
        return (0.0, 0.0)

    mean_v = sum(curr) / n
    contrast = sum(abs(v - mean_v) for v in curr) / n
    if contrast < 2.5:
        return (0.0, 0.0)

    lo = max_shift
    hi = n - max_shift
    if hi - lo < 8:
        return (0.0, 0.0)

    scores: dict[int, float] = {}
    for shift in range(-max_shift, max_shift + 1):
        err = 0.0
        for i in range(lo, hi):
            err += abs(curr[i] - prev[i - shift])
        scores[shift] = err / (hi - lo)

    best_s = min(scores, key=lambda s: scores[s])
    best_err = scores[best_s]
    zero_err = scores[0]
    avg_err = sum(scores.values()) / len(scores)
    if avg_err <= 1e-6:
        return (0.0, 0.0)

    sub_s = float(best_s)
    if -max_shift < best_s < max_shift:
        l_err = scores[best_s - 1]
        r_err = scores[best_s + 1]
        denom = l_err - 2.0 * best_err + r_err
        if abs(denom) > 1e-6:
            delta = 0.5 * (l_err - r_err) / denom
            sub_s += _clamp(delta, -0.5, 0.5)

    # Confidence combines contrast and how much sharper the peak is vs average SAD.
    sharpness = _clamp((avg_err - best_err) / max(1.0, avg_err), 0.0, 1.0)
    contrast_score = _clamp((contrast - 2.5) / 22.0, 0.0, 1.0)
    conf = _clamp(sharpness * 1.45 * (0.45 + 0.55 * contrast_score), 0.0, 1.0)
    if best_s == 0 and abs(sub_s) < 0.08 and zero_err <= best_err + 1e-6:
        sub_s = 0.0
    return (sub_s, conf)


class CameraRotationTracker:
    """Tracks estimated in-game (yaw, pitch, roll) via kinematics + visual fusion."""

    def __init__(self) -> None:
        self.yaw_deg = 0.0
        self.pitch_deg = 0.0
        self.roll_deg = 0.0
        self.confidence = 0.0

        self.deg_per_px_x = 0.16
        self.deg_per_px_y = 0.16
        self.roll_deg_per_sec = 45.0

        self._prev_row_means: list[float] | None = None
        self._prev_col_means: list[float] | None = None
        self._prev_dims: tuple[int, int] | None = None
        self._last_roll_ts: float | None = None
        self._active_roll_key: str | None = None
        self._pending_mouse_dx = 0.0
        self._pending_mouse_dy = 0.0

        self._prev_luma0: list[float] | None = None
        self._prev_luma1: list[float] | None = None
        self._prev_scan_dims: tuple[int, int] | None = None
        self._tracks: list[tuple[float, float, int]] = []
        self._div_ema = 0.0
        self.scan_points: list[tuple[float, float, float, float, bool]] = []
        self.scan_inliers = 0
        self.scan_dir = "Diam"
        self.scan_div = 0.0
        self.scan_roll_delta = 0.0

    def reset(self, yaw: bool = True, pitch: bool = True, roll: bool = True) -> None:
        if yaw:
            self.yaw_deg = 0.0
            self._pending_mouse_dx = 0.0
        if pitch:
            self.pitch_deg = 0.0
            self._pending_mouse_dy = 0.0
        if yaw or pitch:
            self._prev_row_means = None
            self._prev_col_means = None
            self._prev_dims = None
            self._prev_luma0 = None
            self._prev_luma1 = None
            self._prev_scan_dims = None
            self._tracks = []
            self._div_ema = 0.0
            self.scan_points = []
            self.scan_inliers = 0
            self.scan_dir = "Diam"
            self.scan_div = 0.0
            self.scan_roll_delta = 0.0
        if roll:
            self.roll_deg = 0.0
            self._last_roll_ts = None
            self._active_roll_key = None

    def on_mouse_delta(self, dx: int, dy: int) -> None:
        self.yaw_deg = _wrap_deg(self.yaw_deg + dx * self.deg_per_px_x)
        self.pitch_deg = _clamp(self.pitch_deg - dy * self.deg_per_px_y, -88.0, 88.0)
        self._pending_mouse_dx += dx
        self._pending_mouse_dy += dy

    def on_roll_keys(self, held_keys: set[str], now: float) -> None:
        if self._last_roll_ts is not None and self._active_roll_key in ("Z", "C"):
            dt = _clamp(now - self._last_roll_ts, 0.0, 0.25)
            direction = 1.0 if self._active_roll_key == "C" else -1.0
            self.roll_deg = _clamp(self.roll_deg + direction * self.roll_deg_per_sec * dt, -60.0, 60.0)

        self._last_roll_ts = now
        if "C" in held_keys and "Z" not in held_keys:
            self._active_roll_key = "C"
        elif "Z" in held_keys and "C" not in held_keys:
            self._active_roll_key = "Z"
        else:
            self._active_roll_key = None

    def detect_roll_from_rgb(self, width: int, height: int, rgb: bytes) -> tuple[float, float]:
        """Estimate dominant horizon/vertical-line tilt in degrees [-45, +45] and confidence."""
        if width < 32 or height < 24 or len(rgb) < width * height * 3:
            return (0.0, 0.0)

        x0 = max(1, int(width * 0.12))
        x1 = min(width - 1, int(width * 0.88))
        y0 = max(1, int(height * 0.12))
        y1 = min(height - 1, int(height * 0.88))
        if x1 - x0 < 12 or y1 - y0 < 12:
            return (0.0, 0.0)

        stride = width * 3
        luma_raw = [0.0] * (width * height)
        for y in range(max(0, y0 - 3), min(height, y1 + 3)):
            row_off = y * width
            rgb_off = y * stride
            for x in range(max(0, x0 - 3), min(width, x1 + 3)):
                i = rgb_off + x * 3
                luma_raw[row_off + x] = 0.299 * rgb[i] + 0.587 * rgb[i + 1] + 0.114 * rgb[i + 2]

        # 3x3 box blur + radius-2 gradient suppresses staircase aliasing on sharp edges.
        luma = [0.0] * (width * height)
        for y in range(max(1, y0 - 2), min(height - 1, y1 + 2)):
            r_up = (y - 1) * width
            r_md = y * width
            r_dn = (y + 1) * width
            for x in range(max(1, x0 - 2), min(width - 1, x1 + 2)):
                luma[r_md + x] = (
                    luma_raw[r_up + x - 1] + luma_raw[r_up + x] + luma_raw[r_up + x + 1]
                    + luma_raw[r_md + x - 1] + luma_raw[r_md + x] + luma_raw[r_md + x + 1]
                    + luma_raw[r_dn + x - 1] + luma_raw[r_dn + x] + luma_raw[r_dn + x + 1]
                ) / 9.0

        hist = [0.0] * 91
        y_lo = max(2, y0)
        y_hi = min(height - 2, y1)
        x_lo = max(2, x0)
        x_hi = min(width - 2, x1)
        for y in range(y_lo, y_hi):
            r_u2 = (y - 2) * width
            r_u1 = (y - 1) * width
            r_md = y * width
            r_d1 = (y + 1) * width
            r_d2 = (y + 2) * width
            for x in range(x_lo, x_hi):
                gx = (
                    (luma[r_u1 + x + 2] + 2.0 * luma[r_md + x + 2] + luma[r_d1 + x + 2])
                    - (luma[r_u1 + x - 2] + 2.0 * luma[r_md + x - 2] + luma[r_d1 + x - 2])
                )
                gy = (
                    (luma[r_d2 + x - 1] + 2.0 * luma[r_d2 + x] + luma[r_d2 + x + 1])
                    - (luma[r_u2 + x - 1] + 2.0 * luma[r_u2 + x] + luma[r_u2 + x + 1])
                )
                mag2 = gx * gx + gy * gy
                if mag2 < 320.0:
                    continue
                # Fold gradient angle modulo 90 deg so horizontal & vertical edges vote together.
                theta = math.degrees(math.atan2(gy, gx))
                folded = ((theta + 45.0) % 90.0) - 45.0
                idx = int(round(folded + 45.0))
                if 0 <= idx <= 90:
                    hist[idx] += math.sqrt(mag2)

        total = sum(hist)
        if total <= 1e-6:
            return (0.0, 0.0)

        smooth = [0.0] * 91
        for i in range(91):
            left = hist[i - 1] if i > 0 else hist[90]
            right = hist[i + 1] if i < 90 else hist[0]
            smooth[i] = 0.25 * left + 0.5 * hist[i] + 0.25 * right

        peak_idx = max(range(91), key=lambda i: smooth[i])
        peak_val = smooth[peak_idx]
        mean_val = sum(smooth) / 91.0
        if mean_val <= 1e-6:
            return (0.0, 0.0)

        # Parabolic sub-degree peak refinement.
        peak_pos = float(peak_idx)
        l_val = smooth[peak_idx - 1] if peak_idx > 0 else smooth[90]
        r_val = smooth[peak_idx + 1] if peak_idx < 90 else smooth[0]
        denom = l_val - 2.0 * peak_val + r_val
        if abs(denom) > 1e-6:
            peak_pos += _clamp(0.5 * (l_val - r_val) / denom, -0.5, 0.5)

        grad_angle = peak_pos - 45.0
        # Clockwise camera roll tilts horizontal lines counter-clockwise in screen space -> negate.
        roll_deg = -grad_angle
        conf = _clamp((peak_val / mean_val - 1.5) / 4.5, 0.0, 1.0)
        return (roll_deg, conf)

    def detect_flow_from_rgb(self, width: int, height: int, rgb: bytes) -> tuple[float, float, float]:
        """Estimate (d_yaw_deg, d_pitch_deg, confidence) from 1D row/col projection shift."""
        if width < 32 or height < 24 or len(rgb) < width * height * 3:
            return (0.0, 0.0, 0.0)

        x0 = max(0, int(width * 0.12))
        x1 = min(width, int(width * 0.88))
        y0 = max(0, int(height * 0.12))
        y1 = min(height, int(height * 0.88))
        roi_w = x1 - x0
        roi_h = y1 - y0
        if roi_w < 24 or roi_h < 24:
            return (0.0, 0.0, 0.0)

        stride = width * 3
        row_means = [0.0] * roi_h
        col_means = [0.0] * roi_w
        for ry in range(roi_h):
            rgb_off = (y0 + ry) * stride
            row_sum = 0.0
            for rx in range(roi_w):
                i = rgb_off + (x0 + rx) * 3
                lum = 0.299 * rgb[i] + 0.587 * rgb[i + 1] + 0.114 * rgb[i + 2]
                row_sum += lum
                col_means[rx] += lum
            row_means[ry] = row_sum / roi_w
        inv_h = 1.0 / roi_h
        for rx in range(roi_w):
            col_means[rx] *= inv_h

        if self._prev_dims != (width, height) or self._prev_row_means is None or self._prev_col_means is None:
            self._prev_dims = (width, height)
            self._prev_row_means = row_means
            self._prev_col_means = col_means
            return (0.0, 0.0, 0.0)

        shift_x, conf_x = _best_1d_shift(self._prev_col_means, col_means, max_shift=10)
        shift_y, conf_y = _best_1d_shift(self._prev_row_means, row_means, max_shift=10)
        self._prev_row_means = row_means
        self._prev_col_means = col_means

        d_yaw = -(shift_x / roi_w) * HFOV_DEG
        d_pitch = (shift_y / roi_h) * VFOV_DEG
        flow_conf = max(conf_x, conf_y)
        return (d_yaw, d_pitch, flow_conf)

    def detect_pitch_from_horizon_rgb(self, width: int, height: int, rgb: bytes) -> tuple[float, float]:
        """Estimate absolute camera pitch anchor from the sky-to-ground horizon transition."""
        if width < 32 or height < 24 or len(rgb) < width * height * 3:
            return (0.0, 0.0)

        stride = width * 3
        row_luma = [0.0] * height
        x0 = int(width * 0.15)
        x1 = int(width * 0.85)
        span = max(1, x1 - x0)
        for y in range(height):
            off = y * stride
            s = 0.0
            for x in range(x0, x1):
                i = off + x * 3
                s += 0.299 * rgb[i] + 0.587 * rgb[i + 1] + 0.114 * rgb[i + 2]
            row_luma[y] = s / span

        best_y = height // 2
        best_drop = 0.0
        y_lo = max(3, int(height * 0.12))
        y_hi = min(height - 3, int(height * 0.88))
        for y in range(y_lo, y_hi):
            above = (row_luma[y - 3] + row_luma[y - 2] + row_luma[y - 1]) / 3.0
            below = (row_luma[y + 1] + row_luma[y + 2] + row_luma[y + 3]) / 3.0
            drop = above - below
            if drop > best_drop:
                best_drop = drop
                best_y = y

        if best_drop < 26.0:
            return (0.0, 0.0)

        norm_y = best_y / max(1, height - 1)
        pitch_est = _clamp((norm_y - 0.5) * VFOV_DEG, -40.0, 40.0)
        conf = _clamp((best_drop - 26.0) / 70.0, 0.0, 1.0)
        return (pitch_est, conf)

    @staticmethod
    def _sample_bilinear(img: list[float], w: int, h: int, x: float, y: float) -> float | None:
        if x < 0.0 or y < 0.0 or x >= (w - 1) or y >= (h - 1):
            return None
        x0 = int(x)
        y0 = int(y)
        fx = x - x0
        fy = y - y0
        row0 = y0 * w + x0
        row1 = row0 + w
        top = img[row0] * (1.0 - fx) + img[row0 + 1] * fx
        bot = img[row1] * (1.0 - fx) + img[row1 + 1] * fx
        return top * (1.0 - fy) + bot * fy

    @classmethod
    def _lk_refine(
        cls,
        prev: list[float],
        curr: list[float],
        pw: int,
        ph: int,
        px: float,
        py: float,
        u: float,
        v: float,
        iters: int,
        radius: int,
    ) -> tuple[float, float, float, bool]:
        """Iterative Lucas-Kanade optical flow refinement using bilinear interpolation."""
        ix_list: list[float] = []
        iy_list: list[float] = []
        p_vals: list[float] = []
        offs: list[tuple[int, int]] = []
        gxx = gyy = gxy = 0.0
        for oy in range(-radius, radius + 1):
            yy = int(py) + oy
            if yy < 1 or yy >= ph - 1:
                return (u, v, 999.0, False)
            row = yy * pw
            for ox in range(-radius, radius + 1):
                xx = int(px) + ox
                if xx < 1 or xx >= pw - 1:
                    return (u, v, 999.0, False)
                idx = row + xx
                ix = (prev[idx + 1] - prev[idx - 1]) * 0.5
                iy = (prev[idx + pw] - prev[idx - pw]) * 0.5
                ix_list.append(ix)
                iy_list.append(iy)
                p_vals.append(prev[idx])
                offs.append((ox, oy))
                gxx += ix * ix
                gyy += iy * iy
                gxy += ix * iy

        det = gxx * gyy - gxy * gxy
        if det < 1e-2:
            return (u, v, 999.0, False)
        inv_det = 1.0 / det
        n_pix = len(p_vals)

        for _ in range(iters):
            bx = 0.0
            by = 0.0
            for k in range(n_pix):
                ox, oy = offs[k]
                c_val = cls._sample_bilinear(curr, pw, ph, px + ox + u, py + oy + v)
                if c_val is None:
                    return (u, v, 999.0, False)
                it = c_val - p_vals[k]
                bx += ix_list[k] * it
                by += iy_list[k] * it
            du = -(gyy * bx - gxy * by) * inv_det
            dv = -(-gxy * bx + gxx * by) * inv_det
            du = _clamp(du, -4.0, 4.0)
            dv = _clamp(dv, -4.0, 4.0)
            u += du
            v += dv
            if abs(du) + abs(dv) < 0.03:
                break

        res_sum = 0.0
        for k in range(n_pix):
            ox, oy = offs[k]
            c_val = cls._sample_bilinear(curr, pw, ph, px + ox + u, py + oy + v)
            if c_val is None:
                return (u, v, 999.0, False)
            res_sum += abs(c_val - p_vals[k])
        return (u, v, res_sum / n_pix, True)

    def _seed_tracks_in_cells(
        self,
        img: list[float],
        width: int,
        height: int,
        occupied: set[tuple[int, int]],
        grid_cols: int = 16,
        grid_rows: int = 10,
        min_eig: float = 180.0,
    ) -> list[tuple[float, float, int]]:
        x_start, x_end = 6, width - 6
        y_start, y_end = 6, height - 6
        if x_end - x_start < grid_cols * 2 or y_end - y_start < grid_rows * 2:
            return []
        cell_w = (x_end - x_start) / grid_cols
        cell_h = (y_end - y_start) / grid_rows
        seeded: list[tuple[float, float, int]] = []
        for gr in range(grid_rows):
            cy0 = int(y_start + gr * cell_h)
            cy1 = int(y_start + (gr + 1) * cell_h)
            for gc in range(grid_cols):
                if (gc, gr) in occupied:
                    continue
                cx0 = int(x_start + gc * cell_w)
                cx1 = int(x_start + (gc + 1) * cell_w)
                best_eig = 0.0
                px = -1
                py = -1
                for y in range(cy0, cy1, 2):
                    if y < 3 or y >= height - 3:
                        continue
                    for x in range(cx0, cx1, 2):
                        if x < 3 or x >= width - 3:
                            continue
                        gxx = gyy = gxy = 0.0
                        for oy in (-1, 0, 1):
                            row_off = (y + oy) * width
                            for ox in (-1, 0, 1):
                                idx = row_off + x + ox
                                dx_v = img[idx + 1] - img[idx - 1]
                                dy_v = img[idx + width] - img[idx - width]
                                gxx += dx_v * dx_v
                                gyy += dy_v * dy_v
                                gxy += dx_v * dy_v
                        diff = gxx - gyy
                        eig_min = 0.5 * ((gxx + gyy) - math.sqrt(diff * diff + 4.0 * gxy * gxy))
                        if eig_min > best_eig:
                            best_eig = eig_min
                            px = x
                            py = y
                if best_eig >= min_eig and px >= 0 and py >= 0:
                    seeded.append((float(px), float(py), 0))
        return seeded

    def scan_features_rgb(self, width: int, height: int, rgb: bytes) -> dict[str, Any]:
        """Track up to 160 persistent Shi-Tomasi corners (16x10) with Forward-Backward Pyramidal LK."""
        if width < 48 or height < 36 or len(rgb) < width * height * 3:
            self._tracks = []
            self.scan_points = []
            self.scan_inliers = 0
            self.scan_dir = "Diam"
            self.scan_div = 0.0
            self.scan_roll_delta = 0.0
            self._div_ema = 0.0
            return {"d_yaw": 0.0, "d_pitch": 0.0, "d_roll": 0.0, "div": 0.0, "inliers": 0, "dir": "Diam"}

        stride = width * 3
        curr0: list[float] = [0.0] * (width * height)
        for y in range(height):
            src_y = y * stride
            dst_y = y * width
            for x in range(width):
                i = src_y + x * 3
                curr0[dst_y + x] = 0.299 * rgb[i] + 0.587 * rgb[i + 1] + 0.114 * rgb[i + 2]

        w1 = width // 2
        h1 = height // 2
        curr1: list[float] = [0.0] * (w1 * h1)
        for y1 in range(h1):
            r0 = (y1 * 2) * width
            r1 = r0 + width
            dst = y1 * w1
            for x1 in range(w1):
                x0 = x1 * 2
                curr1[dst + x1] = 0.25 * (curr0[r0 + x0] + curr0[r0 + x0 + 1] + curr0[r1 + x0] + curr0[r1 + x0 + 1])

        grid_cols = 16
        grid_rows = 10
        if self._prev_scan_dims != (width, height) or self._prev_luma0 is None or self._prev_luma1 is None:
            self._prev_scan_dims = (width, height)
            self._prev_luma0 = curr0
            self._prev_luma1 = curr1
            self._tracks = self._seed_tracks_in_cells(curr0, width, height, set(), grid_cols, grid_rows, 180.0)
            self.scan_points = [(round(px / width, 3), round(py / height, 3), 0.0, 0.0, True) for px, py, _ in self._tracks]
            self.scan_inliers = len(self._tracks)
            self.scan_dir = "Diam"
            self.scan_div = 0.0
            self.scan_roll_delta = 0.0
            self._div_ema = 0.0
            return {"d_yaw": 0.0, "d_pitch": 0.0, "d_roll": 0.0, "div": 0.0, "inliers": self.scan_inliers, "dir": "Diam"}

        prev0 = self._prev_luma0
        prev1 = self._prev_luma1
        x_start, x_end = 6, width - 6
        y_start, y_end = 6, height - 6
        cell_w = max(1.0, (x_end - x_start) / grid_cols)
        cell_h = max(1.0, (y_end - y_start) / grid_rows)
        half_s = 0.5 * float(min(width, height))
        cx_mid = width * 0.5
        cy_mid = height * 0.5

        surviving_tracks: list[tuple[float, float, int]] = []
        occupied: set[tuple[int, int]] = set()
        matches: list[tuple[float, float, float, float, float, float, float, float]] = []

        for px, py, age in self._tracks:
            # Fast coarse integer seed on Level 1 (handles sharp-edge jumps up to +-10px).
            p1x = int(px) // 2
            p1y = int(py) // 2
            s1_dx = 0
            s1_dy = 0
            best_s1 = 999999.0
            if 2 <= p1x < w1 - 2 and 2 <= p1y < h1 - 2:
                for oy_c in (-4, -2, 0, 2, 4):
                    cy_c = p1y + oy_c
                    if cy_c < 1 or cy_c >= h1 - 1:
                        continue
                    for ox_c in (-4, -2, 0, 2, 4):
                        cx_c = p1x + ox_c
                        if cx_c < 1 or cx_c >= w1 - 1:
                            continue
                        err_c = 0.0
                        for r_o in (-1, 0, 1):
                            pr = (p1y + r_o) * w1 + p1x
                            cr = (cy_c + r_o) * w1 + cx_c
                            err_c += (
                                abs(curr1[cr - 1] - prev1[pr - 1])
                                + abs(curr1[cr] - prev1[pr])
                                + abs(curr1[cr + 1] - prev1[pr + 1])
                            )
                        if err_c < best_s1:
                            best_s1 = err_c
                            s1_dx = ox_c
                            s1_dy = oy_c

            # Forward 2-level Pyramidal LK.
            u1, v1, _r1, ok1 = self._lk_refine(
                prev1, curr1, w1, h1, px * 0.5, py * 0.5, float(s1_dx), float(s1_dy), 2, 1
            )
            if not ok1:
                u1, v1 = float(s1_dx), float(s1_dy)
            u0, v0, res0, ok0 = self._lk_refine(
                prev0, curr0, width, height, px, py, u1 * 2.0, v1 * 2.0, 3, 2
            )
            if not ok0 or res0 > 16.0 or math.hypot(u0, v0) > 20.0:
                continue

            nx_px = px + u0
            ny_px = py + v0
            if nx_px < 5.0 or nx_px > (width - 6.0) or ny_px < 5.0 or ny_px > (height - 6.0):
                continue

            # Forward-Backward consistency check: drop any point that doesn't map back to itself.
            ub, vb, _resb, okb = self._lk_refine(
                curr0, prev0, width, height, nx_px, ny_px, -u0, -v0, 2, 2
            )
            if not okb or math.hypot(u0 + ub, v0 + vb) > 0.85:
                continue

            gc = max(0, min(grid_cols - 1, int((nx_px - x_start) / cell_w)))
            gr = max(0, min(grid_rows - 1, int((ny_px - y_start) / cell_h)))
            occupied.add((gc, gr))
            surviving_tracks.append((nx_px, ny_px, age + 1))

            xn = (nx_px - cx_mid) / half_s
            yn = (ny_px - cy_mid) / half_s
            un = u0 / half_s
            vn = v0 / half_s
            matches.append((nx_px / float(width), ny_px / float(height), xn, yn, un, vn, u0, v0))

        # Replenish only empty cells on the current frame so dots lock onto real new 3D corners.
        new_tracks = self._seed_tracks_in_cells(curr0, width, height, occupied, grid_cols, grid_rows, 180.0)
        self._tracks = (surviving_tracks + new_tracks)[:160]
        self._prev_luma0 = curr0
        self._prev_luma1 = curr1

        tx_n = ty_n = div_s = rot_t = 0.0
        inliers = 0
        pts_out: list[tuple[float, float, float, float, bool]] = []

        if len(matches) >= 6:
            weights = [1.0] * len(matches)
            for _ in range(3):
                sw_sum = mx = my = mu = mv = 0.0
                for m, w in zip(matches, weights):
                    sw_sum += w
                    mx += w * m[2]
                    my += w * m[3]
                    mu += w * m[4]
                    mv += w * m[5]
                if sw_sum < 1e-6:
                    break
                mx /= sw_sum
                my /= sw_sum
                mu /= sw_sum
                mv /= sw_sum
                s_num = r_num = den = 0.0
                for m, w in zip(matches, weights):
                    dx = m[2] - mx
                    dy = m[3] - my
                    du = m[4] - mu
                    dv = m[5] - mv
                    s_num += w * (dx * du + dy * dv)
                    r_num += w * (dx * dv - dy * du)
                    den += w * (dx * dx + dy * dy)
                if den > 1e-6:
                    div_s = s_num / den
                    rot_t = r_num / den
                tx_n = mu - div_s * mx + rot_t * my
                ty_n = mv - div_s * my - rot_t * mx

                for i, m in enumerate(matches):
                    ru = (m[4] - (tx_n + div_s * m[2] - rot_t * m[3])) * half_s
                    rv = (m[5] - (ty_n + div_s * m[3] + rot_t * m[2])) * half_s
                    weights[i] = 1.0 / (1.0 + (ru * ru + rv * rv) / 0.64)

            for m in matches:
                ru = (m[4] - (tx_n + div_s * m[2] - rot_t * m[3])) * half_s
                rv = (m[5] - (ty_n + div_s * m[3] + rot_t * m[2])) * half_s
                ok = math.hypot(ru, rv) < 1.3
                if ok:
                    inliers += 1
                pts_out.append((round(m[0], 3), round(m[1], 3), round(m[6], 2), round(m[7], 2), ok))
        else:
            for m in matches:
                pts_out.append((round(m[0], 3), round(m[1], 3), round(m[6], 2), round(m[7], 2), False))

        tx_px = tx_n * half_s
        ty_px = ty_n * half_s
        d_yaw = -(tx_px / width) * HFOV_DEG
        d_pitch = (ty_px / height) * VFOV_DEG
        d_roll = math.degrees(rot_t)

        if inliers < 6:
            self._div_ema = 0.0
            direction = "Diam"
        else:
            self._div_ema = 0.40 * self._div_ema + 0.60 * div_s
            if abs(d_roll) > 0.65:
                direction = "Miring Kanan" if d_roll > 0.0 else "Miring Kiri"
            elif self._div_ema > 0.0045:
                direction = "Maju"
            elif self._div_ema < -0.0045:
                direction = "Mundur"
            elif d_yaw > 0.50:
                direction = "Putar Kanan"
            elif d_yaw < -0.50:
                direction = "Putar Kiri"
            elif d_pitch > 0.42:
                direction = "Dongak"
            elif d_pitch < -0.42:
                direction = "Tunduk"
            else:
                direction = "Diam"

        self.scan_points = pts_out
        self.scan_inliers = inliers
        self.scan_dir = direction
        self.scan_div = self._div_ema
        self.scan_roll_delta = d_roll
        return {
            "d_yaw": d_yaw,
            "d_pitch": d_pitch,
            "d_roll": d_roll,
            "div": self._div_ema,
            "inliers": inliers,
            "dir": direction,
        }

    def scan_snapshot(self) -> dict[str, Any]:
        return {
            "points": tuple(self.scan_points),
            "inliers": self.scan_inliers,
            "dir": self.scan_dir,
            "div": round(self.scan_div, 4),
            "roll_delta": round(self.scan_roll_delta, 2),
        }

    def analyze_rgb_frame(self, width: int, height: int, rgb: bytes, now: float) -> dict[str, float]:
        """Fuse visual roll, horizon pitch anchor, 144-point scanner, and 1D optical flow."""
        _ = now
        vis_roll, roll_conf = self.detect_roll_from_rgb(width, height, rgb)
        vis_pitch, pitch_conf = self.detect_pitch_from_horizon_rgb(width, height, rgb)
        scan = self.scan_features_rgb(width, height, rgb)
        d_yaw_vis, d_pitch_vis, flow_conf = self.detect_flow_from_rgb(width, height, rgb)

        if scan["inliers"] >= 6:
            d_yaw_use = scan["d_yaw"]
            d_pitch_use = scan["d_pitch"]
            flow_conf = max(flow_conf, min(1.0, scan["inliers"] / 24.0))
            if 0.15 < abs(scan["d_roll"]) < 20.0:
                self.roll_deg = _clamp(self.roll_deg + scan["d_roll"] * 0.45, -60.0, 60.0)
        else:
            d_yaw_use = d_yaw_vis
            d_pitch_use = d_pitch_vis

        if roll_conf >= 0.40:
            alpha = 0.28 * roll_conf
            self.roll_deg = _clamp(self.roll_deg + alpha * (vis_roll - self.roll_deg), -60.0, 60.0)

        if pitch_conf >= 0.45:
            p_alpha = 0.14 * pitch_conf
            self.pitch_deg = _clamp(self.pitch_deg + p_alpha * (vis_pitch - self.pitch_deg), -88.0, 88.0)

        if flow_conf >= 0.35:
            pdx = self._pending_mouse_dx
            pdy = self._pending_mouse_dy
            if abs(pdx) >= 4.0 and (d_yaw_use * pdx) > 0.0:
                est_scale = _clamp(abs(d_yaw_use / pdx), 0.05, 0.45)
                self.deg_per_px_x += 0.12 * (est_scale - self.deg_per_px_x)
            elif abs(pdx) < 2.0 and abs(d_yaw_use) >= 0.4:
                self.yaw_deg = _wrap_deg(self.yaw_deg + d_yaw_use)

            if abs(pdy) >= 4.0 and (d_pitch_use * (-pdy)) > 0.0:
                est_scale_y = _clamp(abs(d_pitch_use / pdy), 0.05, 0.45)
                self.deg_per_px_y += 0.12 * (est_scale_y - self.deg_per_px_y)
            elif abs(pdy) < 2.0 and abs(d_pitch_use) >= 0.4:
                self.pitch_deg = _clamp(self.pitch_deg + d_pitch_use, -88.0, 88.0)

        self._pending_mouse_dx = 0.0
        self._pending_mouse_dy = 0.0
        self.confidence = max(roll_conf, pitch_conf, flow_conf, 0.35)
        return self.snapshot()

    def snapshot(self) -> dict[str, float]:
        return {
            "yaw": round(self.yaw_deg, 1),
            "pitch": round(self.pitch_deg, 1),
            "roll": round(self.roll_deg, 1),
            "conf": round(self.confidence, 2),
        }
