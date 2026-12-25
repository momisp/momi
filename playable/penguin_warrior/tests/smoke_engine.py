#!/usr/bin/env python3
"""企鹅战士 · 无头冒烟（供 CI / playable 目录调用）。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import PenguinWarEngine, Screen  # noqa: E402


def main() -> int:
    e = PenguinWarEngine(seed=0)
    assert e.screen == Screen.STAGE_SELECT
    e.apply_input("confirm")
    assert e.screen == Screen.PLAYING

    p = e._actor_by_id("p1")
    assert p is not None
    x0, y0 = p.tx, p.ty
    for _ in range(45):
        e.apply_input("right", "p1")
        e.update(1 / 60)
    if p.tx <= x0 + 0.3:
        print("FAIL: WASD movement (right)")
        return 1

    e.apply_input("bomb", "p1")
    if not e.bombs:
        print("FAIL: bomb place")
        return 1
    for _ in range(400):
        e.update(1 / 60)

    e.apply_input("back")
    if e.screen != Screen.STAGE_SELECT:
        print("FAIL: esc back to select")
        return 1

    print("PASS smoke_engine")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())