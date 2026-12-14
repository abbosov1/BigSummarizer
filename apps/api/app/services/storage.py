"""Private local filesystem storage with path-traversal protection."""

from __future__ import annotations

import shutil
from pathlib import Path

from app.core.config import get_settings


class LocalPrivateStorage:
    """Stores user uploads outside any public web directory."""

    def __init__(self, root: Path | None = None) -> None:
        self.root = (root or get_settings().storage_root).resolve()
        (self.root / "uploads").mkdir(parents=True, exist_ok=True)
        (self.root / "exports").mkdir(parents=True, exist_ok=True)

    def _safe_path(self, relative: Path) -> Path:
        full = (self.root / relative).resolve()
        if not str(full).startswith(str(self.root)):
            raise ValueError("Path traversal attempt blocked")
        return full

    def save_upload(self, user_id: str, doc_id: str, ext: str, data: bytes) -> str:
        rel = Path("uploads") / user_id / f"{doc_id}.{ext}"
        target = self._safe_path(rel)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return str(rel)

    def read_bytes(self, relative_path: str) -> bytes:
        target = self._safe_path(Path(relative_path))
        return target.read_bytes()

    def delete_file(self, relative_path: str) -> None:
        target = self._safe_path(Path(relative_path))
        if target.is_file():
            target.unlink()

    def delete_user_directory(self, user_id: str) -> None:
        target = self._safe_path(Path("uploads") / user_id)
        if target.is_dir():
            shutil.rmtree(target, ignore_errors=True)
