from __future__ import annotations

import base64
import hashlib
import uuid
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image

from app.config import settings
from app.security import async_fetch_public_bytes


def decode_data_url(data_url: str) -> bytes:
    if not data_url:
        return b""
    if "," in data_url and data_url.startswith("data:"):
        _, b64 = data_url.split(",", 1)
    else:
        b64 = data_url
    return base64.b64decode(b64)


async def load_image_bytes(data_url: str = "", src_url: str = "") -> bytes:
    if data_url:
        raw = decode_data_url(data_url)
        if raw:
            return raw
    if src_url and src_url.startswith(("http://", "https://")):
        _, _, raw = await async_fetch_public_bytes(
            src_url,
            max_bytes=8_000_000,
            allowed_prefixes=("image/",),
            timeout=12.0,
        )
        return raw
    return b""


def save_media_artifact(raw_bytes: bytes, prefix: str = "orig", ext: str = ".png") -> tuple[str, Path]:
    name = f"{prefix}_{uuid.uuid4().hex[:12]}{ext}"
    path = settings.media_cache_dir / name
    path.write_bytes(raw_bytes)
    return name, path


def compute_dhash(img: Image.Image, hash_size: int = 8) -> str:
    gray = img.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.BILINEAR)
    arr = np.asarray(gray, dtype=np.int16)
    diff = arr[:, 1:] > arr[:, :-1]
    bits = "".join("1" if b else "0" for b in diff.flatten())
    return f"{int(bits, 2):016x}"


def _thermal_colormap(norm: np.ndarray) -> np.ndarray:
    """Maps normalized [0,1] float array to RGB thermal heatmap (navy -> cyan -> yellow -> red)."""
    v = np.clip(norm, 0.0, 1.0)
    r = np.clip(np.where(v < 0.5, 0.0, (v - 0.5) * 2.0), 0.0, 1.0)
    g = np.clip(np.where(v < 0.25, v * 4.0, np.where(v < 0.75, 1.0, (1.0 - v) * 4.0)), 0.0, 1.0)
    b = np.clip(np.where(v < 0.5, 1.0 - v * 1.5, 0.0), 0.0, 1.0)
    rgb = np.stack([r, g, b], axis=-1)
    return (rgb * 255).astype(np.uint8)


def compute_ela_heatmap(img: Image.Image, quality: int = 90) -> dict:
    rgb = img.convert("RGB")
    max_side = 1024
    if max(rgb.size) > max_side:
        rgb.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)

    buf = BytesIO()
    rgb.save(buf, format="JPEG", quality=quality)
    buf.seek(0)
    recompressed = Image.open(buf).convert("RGB")

    orig_arr = np.asarray(rgb, dtype=np.float32)
    comp_arr = np.asarray(recompressed, dtype=np.float32)
    diff = np.abs(orig_arr - comp_arr).mean(axis=2)

    p99 = float(np.percentile(diff, 99.2))
    scale = max(p99, 12.0)
    norm = np.clip(diff / scale, 0.0, 1.0)

    # Grid-block variance: splicing leaves isolated bright patches against darker uniform background.
    h, w = diff.shape
    bh, bw = max(h // 8, 8), max(w // 8, 8)
    blocks = []
    for y in range(0, h - bh + 1, bh):
        for x in range(0, w - bw + 1, bw):
            blocks.append(float(diff[y : y + bh, x : x + bw].mean()))
    if len(blocks) >= 4:
        b_arr = np.array(blocks, dtype=np.float32)
        median_b = float(np.median(b_arr)) + 1e-4
        peak_ratio = float(np.max(b_arr)) / median_b
        std_b = float(np.std(b_arr))
        ela_score = int(np.clip((peak_ratio - 1.5) * 26.0 + std_b * 3.5, 0, 100))
    else:
        peak_ratio = 1.0
        ela_score = 0

    heat_rgb = _thermal_colormap(norm)
    heat_img = Image.fromarray(heat_rgb, mode="RGB")
    out_buf = BytesIO()
    heat_img.save(out_buf, format="PNG")
    filename, path = save_media_artifact(out_buf.getvalue(), prefix="ela", ext=".png")

    return {
        "ela_score": ela_score,
        "peak_ratio": round(peak_ratio, 2),
        "ela_filename": filename,
        "ela_path": path,
        "detail": (
            f"Chỉ số lệch mức nén cục bộ ELA = {ela_score}/100 (tỷ lệ vùng đỉnh/trung vị = {peak_ratio:.2f}x)."
        ),
    }


def compute_fft_score(img: Image.Image) -> dict:
    gray = img.convert("L")
    size = 256
    gray = gray.resize((size, size), Image.Resampling.BILINEAR)
    arr = np.asarray(gray, dtype=np.float32)
    arr = arr - arr.mean()

    fft = np.fft.fftshift(np.fft.fft2(arr))
    mag = np.log1p(np.abs(fft))

    cy, cx = size // 2, size // 2
    y, x = np.ogrid[:size, :size]
    radius = np.sqrt((y - cy) ** 2 + (x - cx) ** 2)

    mid_band = mag[(radius >= 24) & (radius < 72)]
    high_band = mag[(radius >= 72) & (radius <= 122)]
    mid_mean = float(mid_band.mean()) + 1e-5
    high_mean = float(high_band.mean())
    high_p99 = float(np.percentile(high_band, 99.5))
    peak_spike = (high_p99 - high_mean) / (float(high_band.std()) + 1e-5)
    hf_ratio = high_mean / mid_mean

    score = int(np.clip((peak_spike - 3.0) * 18.0 + max(0.0, (0.62 - hf_ratio) * 90.0), 0, 100))
    return {
        "fft_score": score,
        "hf_ratio": round(hf_ratio, 3),
        "peak_spike": round(peak_spike, 2),
        "detail": f"Phân tích phổ tần số 2D FFT = {score}/100 (tỷ lệ dải cao = {hf_ratio:.2f}, đỉnh tuần hoàn = {peak_spike:.2f}σ).",
    }


def compute_noise_inconsistency(img: Image.Image) -> dict:
    gray = img.convert("L")
    if max(gray.size) > 768:
        gray.thumbnail((768, 768), Image.Resampling.BILINEAR)
    arr = np.asarray(gray, dtype=np.float32)
    if arr.shape[0] < 32 or arr.shape[1] < 32:
        return {"noise_score": 0, "detail": "Ảnh quá nhỏ để đo phương sai nhiễu."}

    # 3x3 Laplacian high-pass residual
    lap = (
        -4.0 * arr[1:-1, 1:-1]
        + arr[:-2, 1:-1]
        + arr[2:, 1:-1]
        + arr[1:-1, :-2]
        + arr[1:-1, 2:]
    )
    h, w = lap.shape
    bh, bw = max(h // 6, 8), max(w // 6, 8)
    stds = []
    for y in range(0, h - bh + 1, bh):
        for x in range(0, w - bw + 1, bw):
            stds.append(float(np.std(lap[y : y + bh, x : x + bw])))
    if len(stds) < 4:
        return {"noise_score": 0, "detail": "Không đủ khối đo nhiễu."}

    s_arr = np.array(stds, dtype=np.float32)
    cv = float(np.std(s_arr) / (np.mean(s_arr) + 1e-4))
    noise_score = int(np.clip((cv - 0.45) * 75.0, 0, 100))
    return {
        "noise_score": noise_score,
        "cv": round(cv, 2),
        "detail": f"Độ bất đồng nhất nhiễu bề mặt = {noise_score}/100 (CV = {cv:.2f}).",
    }


def hash_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]
