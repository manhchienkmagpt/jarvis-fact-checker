from __future__ import annotations

import asyncio
from io import BytesIO

import numpy as np
from PIL import Image

from app.config import settings
from app.forensics.signal_analysis import _thermal_colormap, save_media_artifact
from app.schemas.models import AudioAnalysisReport, ForensicSignal

_whisper_model = None


def decode_audio_to_pcm16k(raw_bytes: bytes) -> tuple[np.ndarray, float]:
    """Decodes WebM/OGG/MP3/WAV bytes into 16kHz mono float32 PCM using PyAV (zero ffmpeg.exe)."""
    import av

    samples_list: list[np.ndarray] = []
    with av.open(BytesIO(raw_bytes)) as container:
        audio_streams = [s for s in container.streams if s.type == "audio"]
        if not audio_streams:
            raise ValueError("Không tìm thấy luồng âm thanh trong tệp.")
        stream = audio_streams[0]
        resampler = av.AudioResampler(format="fltp", layout="mono", rate=16000)
        for frame in container.decode(stream):
            for out_frame in resampler.resample(frame):
                arr = out_frame.to_ndarray()
                samples_list.append(arr.reshape(-1).astype(np.float32))
        for out_frame in resampler.resample(None):
            arr = out_frame.to_ndarray()
            samples_list.append(arr.reshape(-1).astype(np.float32))

    if not samples_list:
        raise ValueError("Âm thanh trống hoặc quá ngắn.")
    pcm = np.concatenate(samples_list)
    duration = len(pcm) / 16000.0
    return pcm, duration


def analyze_voice_clone_signals(pcm: np.ndarray, sample_rate: int = 16000) -> dict:
    """Computes local spectral & temporal indicators for potential AI voice cloning."""
    signals: list[ForensicSignal] = []
    n_fft = 512
    hop = 256
    if len(pcm) < n_fft * 4:
        return {
            "score": 0,
            "risk": "low",
            "spectrogram_filename": "",
            "signals": [
                ForensicSignal(
                    name="Độ dài âm thanh",
                    category="heuristic_indicator",
                    level="info",
                    detail="Đoạn ghi âm quá ngắn (<0.5s) để phân tích phổ giọng nói.",
                )
            ],
        }

    # Cap spectrogram visualization to first 25s
    vis_pcm = pcm[: sample_rate * 25]
    frames = []
    window = np.hanning(n_fft).astype(np.float32)
    for start in range(0, len(vis_pcm) - n_fft, hop):
        seg = vis_pcm[start : start + n_fft] * window
        spec = np.abs(np.fft.rfft(seg))
        frames.append(spec)
    mag = np.stack(frames, axis=1)  # (freq_bins, time_frames)
    log_mag = np.log1p(mag * 10.0)

    # 1) High-frequency energy ratio (5.5kHz - 8kHz vs 0.3kHz - 3.5kHz)
    freqs = np.fft.rfftfreq(n_fft, d=1.0 / sample_rate)
    speech_band = mag[(freqs >= 300) & (freqs <= 3500), :]
    high_band = mag[(freqs >= 5500) & (freqs <= 7800), :]
    hf_ratio = float(high_band.mean() / (speech_band.mean() + 1e-6))

    # 2) Silence floor flatness (TTS often yields near-zero synthetic digital silence between phrases)
    frame_rms = np.sqrt(np.mean(mag**2, axis=0))
    p10 = float(np.percentile(frame_rms, 10))
    p90 = float(np.percentile(frame_rms, 90)) + 1e-6
    silence_ratio = p10 / p90

    # 3) Spectral flux smoothness (over-smoothed vocoder output has low temporal variance)
    norm_spec = mag / (np.sum(mag, axis=0, keepdims=True) + 1e-6)
    flux = np.sqrt(np.sum(np.diff(norm_spec, axis=1) ** 2, axis=0))
    flux_cv = float(np.std(flux) / (np.mean(flux) + 1e-6))

    score = 15
    if hf_ratio < 0.035:
        score += 24
        signals.append(
            ForensicSignal(
                name="Suy hao phổ tần số cao (Vocoder Cutoff)",
                category="heuristic_indicator",
                level="medium",
                detail=f"Tỷ lệ năng lượng dải cao 5.5–7.8kHz thấp bất thường ({hf_ratio:.3f}), hay gặp ở TTS/vocoder hoặc video nén mạnh.",
            )
        )
    else:
        signals.append(
            ForensicSignal(
                name="Dải phổ tần số cao",
                category="heuristic_indicator",
                level="info",
                detail=f"Tỷ lệ năng lượng dải cao bình thường ({hf_ratio:.3f}).",
            )
        )

    if silence_ratio < 0.008:
        score += 22
        signals.append(
            ForensicSignal(
                name="Khoảng lặng nhân tạo (Synthetic Silence Floor)",
                category="heuristic_indicator",
                level="medium",
                detail="Nền nhiễu giữa các câu gần như bằng 0 tuyệt đối, dấu hiệu thường thấy ở giọng đọc AI tổng hợp hoặc đã qua lọc ồn cực mạnh.",
            )
        )

    if flux_cv < 0.55:
        score += 18
        signals.append(
            ForensicSignal(
                name="Độ đồng đều chuyển tiếp phổ",
                category="heuristic_indicator",
                level="medium",
                detail=f"Biến thiên phổ giọng nói khá phẳng (CV={flux_cv:.2f}), ít vi biến động tự nhiên.",
            )
        )

    score = int(np.clip(score, 0, 100))
    risk = "elevated" if score >= 62 else "moderate" if score >= 38 else "low"

    # Render spectrogram image (flip vertically so low freq at bottom)
    spec_norm = log_mag / (float(np.percentile(log_mag, 99.5)) + 1e-5)
    spec_rgb = _thermal_colormap(np.flipud(spec_norm))
    spec_img = Image.fromarray(spec_rgb, mode="RGB").resize((520, 180), Image.Resampling.BILINEAR)
    out = BytesIO()
    spec_img.save(out, format="PNG")
    spec_name, _ = save_media_artifact(out.getvalue(), prefix="spec", ext=".png")

    return {
        "score": score,
        "risk": risk,
        "spectrogram_filename": spec_name,
        "signals": signals,
    }


def _transcribe_pcm_sync(pcm: np.ndarray) -> tuple[str, str]:
    global _whisper_model
    from faster_whisper import WhisperModel

    if _whisper_model is None:
        _whisper_model = WhisperModel(
            settings.whisper_model,
            device="cpu",
            compute_type="int8",
            download_root=str(settings.models_dir / "whisper"),
        )
    segments, info = _whisper_model.transcribe(
        pcm,
        beam_size=1,
        vad_filter=True,
    )
    text = " ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()
    return text, getattr(info, "language", "vi") or "vi"


async def analyze_audio_bytes(raw_bytes: bytes, *, run_stt: bool = True) -> AudioAnalysisReport:
    pcm, duration = await asyncio.to_thread(decode_audio_to_pcm16k, raw_bytes)
    forensics = await asyncio.to_thread(analyze_voice_clone_signals, pcm)

    transcript = ""
    lang = "vi"
    if run_stt:
        try:
            transcript, lang = await asyncio.to_thread(_transcribe_pcm_sync, pcm)
        except Exception as exc:
            transcript = f"[Không thể gỡ băng tự động lúc này: {exc}]"

    spec_url = (
        f"/api/media/{forensics['spectrogram_filename']}"
        if forensics.get("spectrogram_filename")
        else ""
    )
    return AudioAnalysisReport(
        transcript=transcript,
        language=lang,
        duration_sec=round(duration, 1),
        voice_clone_risk=forensics["risk"],
        voice_clone_score=forensics["score"],
        spectrogram_url=spec_url,
        signals=forensics["signals"],
    )
