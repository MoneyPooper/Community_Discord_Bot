import asyncio
import json
import logging
import os
import tempfile
from pathlib import Path
from typing import Any

from config import STORAGE_DIR, BACKUP_DIR, JSON_DEFAULTS

log = logging.getLogger("bot.storage")
_locks: dict[str, asyncio.Lock] = {}

class JSONStore:
    """Small async JSON store with per-file locks and atomic replacement."""
    def __init__(self, filename: str):
        if filename not in JSON_DEFAULTS:
            raise ValueError(f"Unknown storage file: {filename}")
        self.path = STORAGE_DIR / filename
        self.lock = _locks.setdefault(filename, asyncio.Lock())
        self.default = JSON_DEFAULTS[filename]

    async def initialize(self) -> None:
        STORAGE_DIR.mkdir(parents=True, exist_ok=True)
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        async with self.lock:
            if not self.path.exists():
                await self._write_unlocked(self.default)
            else:
                try:
                    await asyncio.to_thread(self._read_sync)
                except (json.JSONDecodeError, OSError, UnicodeDecodeError):
                    stamp = __import__('datetime').datetime.now().strftime('%Y%m%d-%H%M%S')
                    corrupt = BACKUP_DIR / f"{self.path.stem}-corrupt-{stamp}.json"
                    try:
                        await asyncio.to_thread(os.replace, self.path, corrupt)
                    except OSError:
                        pass
                    await self._write_unlocked(self.default)
                    log.exception("Recovered invalid JSON file %s", self.path)

    def _read_sync(self) -> Any:
        with self.path.open("r", encoding="utf-8") as f:
            return json.load(f)

    async def read(self) -> Any:
        await self.initialize()
        async with self.lock:
            try:
                return await asyncio.to_thread(self._read_sync)
            except (json.JSONDecodeError, OSError, UnicodeDecodeError):
                log.exception("Could not read %s; returning default", self.path)
                return self.default.copy() if isinstance(self.default, dict) else self.default

    def _write_sync(self, data: Any) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=self.path.name, suffix=".tmp", dir=self.path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_name, self.path)
        finally:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)

    async def _write_unlocked(self, data: Any) -> None:
        await asyncio.to_thread(self._write_sync, data)

    async def write(self, data: Any) -> None:
        await self.initialize()
        async with self.lock:
            await self._write_unlocked(data)

    async def update(self, mutator):
        await self.initialize()
        async with self.lock:
            try:
                data = await asyncio.to_thread(self._read_sync)
            except (json.JSONDecodeError, OSError, UnicodeDecodeError):
                data = self.default.copy() if isinstance(self.default, dict) else self.default
            result = mutator(data)
            if asyncio.iscoroutine(result):
                await result
            await self._write_unlocked(data)
            return data

async def initialize_all() -> None:
    await asyncio.gather(*(JSONStore(name).initialize() for name in JSON_DEFAULTS))
