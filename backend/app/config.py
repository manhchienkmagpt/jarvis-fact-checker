from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = PROJECT_ROOT / "backend"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    jarvis_host: str = "127.0.0.1"
    jarvis_port: int = 8765
    jarvis_token: str = "jarvis-local-dev-token"

    agy_enabled: bool = True
    agy_bin: str = "agy"
    agy_fast_model: str = "gemini-4-hydrogen-low"
    agy_fast_effort: str = "low"
    agy_deep_model: str = "gemini-4-hydrogen-medium"
    agy_deep_effort: str = "medium"
    agy_concurrency: int = 3
    agy_vision_enabled: bool = True

    onnx_deepfake_enabled: bool = True
    whisper_model: str = "base"
    cache_ttl_hours: int = 24

    @property
    def data_dir(self) -> Path:
        path = BACKEND_DIR / "data"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def media_cache_dir(self) -> Path:
        path = self.data_dir / "media_cache"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def models_dir(self) -> Path:
        path = self.data_dir / "models"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def db_path(self) -> Path:
        return self.data_dir / "jarvis.db"


settings = Settings()
