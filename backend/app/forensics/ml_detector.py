from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

from app.config import settings


class LocalOnnxDetector:
    """Optional CPU ONNX deepfake/AI-image classifier with graceful fallback."""

    def __init__(self) -> None:
        self._session = None
        self._model_path: Path | None = None
        self._checked = False

    def _discover_model(self) -> Path | None:
        if not settings.onnx_deepfake_enabled:
            return None
        for candidate in settings.models_dir.glob("*.onnx"):
            if "deepfake" in candidate.name.lower() or "ai_image" in candidate.name.lower():
                return candidate
        return None

    def _ensure_loaded(self) -> bool:
        if self._checked:
            return self._session is not None
        self._checked = True
        path = self._discover_model()
        if path is None:
            return False
        try:
            import onnxruntime as ort

            self._session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
            self._model_path = path
            return True
        except Exception:
            self._session = None
            return False

    def status(self) -> str:
        if not settings.onnx_deepfake_enabled:
            return "disabled"
        return "ready" if self._ensure_loaded() else "optional_weights_not_installed"

    def predict(self, img: Image.Image) -> dict:
        if not self._ensure_loaded() or self._session is None:
            return {
                "available": False,
                "score": None,
                "detail": "Chưa nạp trọng số ONNX Deepfake tùy chọn (đang dùng ELA + FFT + Metadata + Vision).",
            }
        try:
            inp = self._session.get_inputs()[0]
            shape = inp.shape
            h = shape[2] if len(shape) == 4 and isinstance(shape[2], int) else 224
            w = shape[3] if len(shape) == 4 and isinstance(shape[3], int) else 224
            rgb = img.convert("RGB").resize((w, h), Image.Resampling.BILINEAR)
            arr = np.asarray(rgb, dtype=np.float32) / 255.0
            mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
            std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
            arr = ((arr - mean) / std).transpose(2, 0, 1)[None, ...]
            outputs = self._session.run(None, {inp.name: arr})
            logits = np.asarray(outputs[0]).flatten().astype(np.float32)
            if logits.size == 1:
                prob = float(1.0 / (1.0 + np.exp(-logits[0])))
            else:
                exps = np.exp(logits - np.max(logits))
                probs = exps / np.sum(exps)
                prob = float(probs[1] if probs.size > 1 else probs[0])
            score = int(np.clip(prob * 100, 0, 100))
            return {
                "available": True,
                "score": score,
                "detail": f"Model ONNX cục bộ ({self._model_path.name if self._model_path else 'onnx'}) ước lượng mức nghi vấn AI/Deepfake: {score}/100.",
            }
        except Exception as exc:
            return {
                "available": False,
                "score": None,
                "detail": f"Lỗi chạy ONNX cục bộ: {exc}",
            }


onnx_detector = LocalOnnxDetector()
