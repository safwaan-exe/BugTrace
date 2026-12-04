import os
from pathlib import Path
from pydantic import BaseModel, Field


class Settings(BaseModel):
    data: Path = Path(os.getenv("BUGTRACE_DATA", ".bugtrace"))
    origins: list[str] = os.getenv("BUGTRACE_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(
        ","
    )
    model: str = os.getenv("BUGTRACE_MODEL", "")
    context: int = Field(default=int(os.getenv("BUGTRACE_CONTEXT", "4096")), ge=1024, le=32768)
    timeout: int = Field(default=int(os.getenv("BUGTRACE_TIMEOUT", "180")), ge=5, le=600)
    max_tokens: int = Field(default=int(os.getenv("BUGTRACE_MAX_TOKENS", "1024")), ge=128, le=8192)
    attempts: int = Field(default=int(os.getenv("BUGTRACE_ATTEMPTS", "2")), ge=1, le=3)


settings = Settings()
