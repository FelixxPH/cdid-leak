"""Visual + kinematic in-game camera rotation detector (pure Python stdlib)."""

from __future__ import annotations

import math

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

    def analyze_rgb_frame(self, width: int, height: int, rgb: bytes, now: float) -> dict[str, float]:
        """Fuse visual roll, horizon pitch anchor, and 1D optical flow with kinematic state."""
        _ = now
        vis_roll, roll_conf = self.detect_roll_from_rgb(width, height, rgb)
        vis_pitch, pitch_conf = self.detect_pitch_from_horizon_rgb(width, height, rgb)
        d_yaw_vis, d_pitch_vis, flow_conf = self.detect_flow_from_rgb(width, height, rgb)

        if roll_conf >= 0.40:
            alpha = 0.28 * roll_conf
            self.roll_deg = _clamp(self.roll_deg + alpha * (vis_roll - self.roll_deg), -60.0, 60.0)

        if pitch_conf >= 0.45:
            p_alpha = 0.14 * pitch_conf
            self.pitch_deg = _clamp(self.pitch_deg + p_alpha * (vis_pitch - self.pitch_deg), -88.0, 88.0)

        if flow_conf >= 0.35:
            pdx = self._pending_mouse_dx
            pdy = self._pending_mouse_dy
            if abs(pdx) >= 4.0 and (d_yaw_vis * pdx) > 0.0:
                est_scale = _clamp(abs(d_yaw_vis / pdx), 0.05, 0.45)
                self.deg_per_px_x += 0.12 * (est_scale - self.deg_per_px_x)
            elif abs(pdx) < 2.0 and abs(d_yaw_vis) >= 0.4:
                self.yaw_deg = _wrap_deg(self.yaw_deg + d_yaw_vis)

            if abs(pdy) >= 4.0 and (d_pitch_vis * (-pdy)) > 0.0:
                est_scale_y = _clamp(abs(d_pitch_vis / pdy), 0.05, 0.45)
                self.deg_per_px_y += 0.12 * (est_scale_y - self.deg_per_px_y)
            elif abs(pdy) < 2.0 and abs(d_pitch_vis) >= 0.4:
                self.pitch_deg = _clamp(self.pitch_deg + d_pitch_vis, -88.0, 88.0)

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
