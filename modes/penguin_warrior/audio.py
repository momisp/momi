"""企鹅战士 · pygame 音效（CC0 Kenney，缺失文件时静默）。"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

try:
    import pygame.mixer
except ImportError:  # pragma: no cover
    pygame = None  # type: ignore

ROOT = Path(__file__).resolve().parent
SFX_DIR = ROOT / "assets" / "sfx"
MANIFEST = SFX_DIR / "manifest.json"

DEFAULT_VOL = {"bgm": 0.35, "sfx": 0.5}


class PenguinAudio:
    def __init__(self) -> None:
        self.enabled = True
        self.muted = False
        self._sounds: dict[str, Any] = {}
        self._last_play: dict[str, float] = {}
        self._cooldown_ms: dict[str, int] = {}
        self._vol = dict(DEFAULT_VOL)
        self._bgm_track: str | None = None
        self._mixer_ok = False

        if pygame is None:
            return
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=22050, size=-16, channels=8, buffer=512)
            self._mixer_ok = True
        except pygame.error:
            return

        if MANIFEST.is_file():
            data = json.loads(MANIFEST.read_text(encoding="utf-8"))
            self._vol.update(data.get("volume", {}))
            self._cooldown_ms = {k: int(v) for k, v in data.get("cooldown_ms", {}).items()}

        for path in sorted(SFX_DIR.glob("*.ogg")):
            key = path.stem
            if key.startswith("bgm_"):
                continue
            try:
                self._sounds[key] = pygame.mixer.Sound(str(path))
            except pygame.error:
                pass

    def toggle_mute(self) -> bool:
        self.muted = not self.muted
        if self._mixer_ok and pygame:
            if self.muted:
                pygame.mixer.music.pause()
            elif self._bgm_track:
                pygame.mixer.music.unpause()
        return self.muted

    def play(self, event: str, *, allow_duplicate: bool = False) -> None:
        if not self._mixer_ok or not self.enabled or self.muted:
            return
        now = time.monotonic()
        cd = self._cooldown_ms.get(event, 0) / 1000.0
        if not allow_duplicate and cd > 0:
            last = self._last_play.get(event, 0.0)
            if now - last < cd:
                return
        self._last_play[event] = now
        snd = self._sounds.get(event)
        if snd is None:
            return
        snd.set_volume(self._vol.get("sfx", 0.5))
        snd.play()

    def play_bgm(self, track: str = "bgm_battle") -> None:
        if not self._mixer_ok or not self.enabled or pygame is None:
            return
        path = SFX_DIR / f"{track}.ogg"
        if not path.is_file():
            return
        if self._bgm_track == track and pygame.mixer.music.get_busy():
            return
        try:
            pygame.mixer.music.load(str(path))
            pygame.mixer.music.set_volume(0.0 if self.muted else self._vol.get("bgm", 0.35))
            pygame.mixer.music.play(-1)
            self._bgm_track = track
        except pygame.error:
            pass

    def stop_bgm(self) -> None:
        if self._mixer_ok and pygame:
            pygame.mixer.music.stop()
            self._bgm_track = None

    def set_screen_bgm(self, screen: str) -> None:
        if screen == "stage_select":
            self.play_bgm("bgm_menu")
        elif screen in ("playing", "paused"):
            self.play_bgm("bgm_battle")
        else:
            pass