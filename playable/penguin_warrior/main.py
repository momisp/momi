#!/usr/bin/env python3
"""企鹅战士 · pygame 入口（单机 / 本地双人）。"""
from __future__ import annotations

import sys
from pathlib import Path

import pygame

from engine import ItemKind, PenguinWarEngine, Screen, Tile, load_balance

HERE = Path(__file__).resolve().parent


def hex_color(s: str) -> tuple[int, int, int]:
    s = s.lstrip("#")
    return tuple(int(s[i : i + 2], 16) for i in (0, 2, 4))


class PenguinWarApp:
    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption("企鹅战士 · Penguin Wars")
        self.balance = load_balance()
        self.tile = self.balance["meta"]["tile_px"]
        g = self.balance["grid"]
        self.cols, self.rows = g["cols"], g["rows"]
        hud_h = 56
        self.play_w = self.cols * self.tile
        self.play_h = self.rows * self.tile
        self.w = max(900, self.play_w + 40)
        self.h = self.play_h + hud_h + 40
        self.screen = pygame.display.set_mode((self.w, self.h))
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("dejavusans", 22)
        self.font_lg = pygame.font.SysFont("dejavusans", 28, bold=True)
        self.eng = PenguinWarEngine()

    def run(self) -> None:
        while True:
            dt = self.clock.tick(60) / 1000.0
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit(0)
                if event.type == pygame.KEYDOWN:
                    self._on_key(event.key)
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self._on_click(event.pos)

            if self.eng.screen == Screen.PLAYING:
                self.eng.update(dt)
            self._draw()
            pygame.display.flip()

    def _on_key(self, key: int) -> None:
        eng = self.eng
        if eng.screen == Screen.STAGE_SELECT:
            if key in (pygame.K_LEFT, pygame.K_a):
                eng.apply_input("left")
            elif key in (pygame.K_RIGHT, pygame.K_d):
                eng.apply_input("right")
            elif key in (pygame.K_RETURN, pygame.K_SPACE):
                eng.apply_input("confirm")
            elif key == pygame.K_2:
                eng.apply_input("toggle_2p")
            return

        if eng.screen in (Screen.STAGE_CLEAR, Screen.GAME_OVER, Screen.CONTINUE):
            if key in (pygame.K_RETURN, pygame.K_SPACE):
                eng.apply_input("confirm")
            if eng.screen == Screen.CONTINUE and key == pygame.K_ESCAPE:
                eng.apply_input("cancel")
            return

        if key == pygame.K_p:
            eng.apply_input("pause")
        if key == pygame.K_ESCAPE:
            eng.apply_input("back")
        if key == pygame.K_SPACE:
            eng.apply_input("bomb", "p1")
        if key == pygame.K_RETURN:
            eng.apply_input("bomb", "p2")

        p1_map = {
            pygame.K_w: "up",
            pygame.K_s: "down",
            pygame.K_a: "left",
            pygame.K_d: "right",
        }
        p2_map = {
            pygame.K_UP: "up",
            pygame.K_DOWN: "down",
            pygame.K_LEFT: "left",
            pygame.K_RIGHT: "right",
        }
        if key in p1_map:
            eng.apply_input(p1_map[key], "p1")
        if key in p2_map:
            eng.apply_input(p2_map[key], "p2")

    def _on_click(self, pos: tuple[int, int]) -> None:
        eng = self.eng
        if eng.screen != Screen.STAGE_SELECT:
            return
        cx = self.w // 2
        for i, wid in enumerate(range(1, 8)):
            bx = 80 + i * ((self.w - 160) // 7)
            by = self.h // 2 - 30
            rect = pygame.Rect(bx - 40, by - 40, 80, 100)
            if rect.collidepoint(pos):
                eng.cursor_world = wid
                eng.apply_input("confirm")
                return

    def _draw(self) -> None:
        self.screen.fill((18, 24, 38))
        if self.eng.screen == Screen.STAGE_SELECT:
            self._draw_select()
        else:
            self._draw_play()

    def _draw_select(self) -> None:
        eng = self.eng
        tier = eng.tier_for_next_pick()
        tier_lbl = eng.tier_row(tier)["label"]
        title = self.font_lg.render("企鹅战士 · 选关", True, (240, 248, 255))
        self.screen.blit(title, (self.w // 2 - title.get_width() // 2, 24))
        sub = self.font.render(
            f"已通关大关 {len(eng.session.cleared_worlds)} · 下一局难度 {tier_lbl}  |  2: 双人 {('[开]' if eng.session.two_player else '[关]')}",
            True,
            (180, 200, 220),
        )
        self.screen.blit(sub, (self.w // 2 - sub.get_width() // 2, 60))

        for i, w in enumerate(self.balance["worlds"]):
            wid = w["id"]
            bx = 80 + i * ((self.w - 160) // 7)
            by = self.h // 2
            pal = [hex_color(c) for c in w["palette"]]
            rect = pygame.Rect(bx - 44, by - 48, 88, 96)
            sel = wid == eng.cursor_world
            pygame.draw.rect(self.screen, pal[1] if sel else pal[0], rect, border_radius=8)
            pygame.draw.rect(self.screen, (255, 255, 255) if sel else pal[2], rect, 3, border_radius=8)
            name = self.font.render(w["name"], True, (255, 255, 255))
            self.screen.blit(name, (bx - name.get_width() // 2, by + 8))
            pygame.draw.circle(self.screen, (20, 30, 40), (bx, by - 20), 18)
            pygame.draw.circle(self.screen, (240, 250, 255), (bx, by - 22), 14)

        hint = self.font.render("← → 选关 · 空格/回车 开始 · Esc 战斗中返回", True, (140, 155, 175))
        self.screen.blit(hint, (self.w // 2 - hint.get_width() // 2, self.h - 36))

    def _draw_play(self) -> None:
        eng = self.eng
        world = eng.world_row(eng.meta.world_id)
        pal = [hex_color(c) for c in world["palette"]]
        ox = (self.w - self.play_w) // 2
        oy = 48

        for y in range(eng.rows):
            for x in range(eng.cols):
                t = eng.tiles[y][x]
                rx = ox + x * self.tile
                ry = oy + y * self.tile
                rect = pygame.Rect(rx, ry, self.tile, self.tile)
                if t == Tile.HARD:
                    pygame.draw.rect(self.screen, pal[2], rect)
                    pygame.draw.rect(self.screen, (0, 0, 0), rect, 1)
                elif t == Tile.SOFT:
                    pygame.draw.rect(self.screen, pal[1], rect)
                    pygame.draw.rect(self.screen, pal[2], rect, 2)
                elif t == Tile.TRAP:
                    pygame.draw.rect(self.screen, pal[0], rect)
                    pygame.draw.line(self.screen, (200, 60, 60), rect.topleft, rect.bottomright, 2)
                else:
                    pygame.draw.rect(self.screen, pal[0], rect)
                    if (x + y) % 2 == 0:
                        pygame.draw.rect(self.screen, tuple(min(255, c + 8) for c in pal[0]), rect, 0)

        for it in eng.items:
            cx = ox + it.tx * self.tile + self.tile // 2
            cy = oy + it.ty * self.tile + self.tile // 2
            col = (255, 220, 80)
            if it.kind == ItemKind.FIRE_UP:
                col = (255, 120, 60)
            elif it.kind == ItemKind.SPEED_UP:
                col = (100, 255, 180)
            pygame.draw.circle(self.screen, col, (cx, cy), 10)

        for ex in eng.explosions:
            alpha = min(255, int(255 * ex.time_left / 0.45))
            cx = ox + ex.tx * self.tile + self.tile // 2
            cy = oy + ex.ty * self.tile + self.tile // 2
            s = pygame.Surface((self.tile, self.tile), pygame.SRCALPHA)
            pygame.draw.rect(s, (255, 200, 80, alpha), s.get_rect().inflate(-4, -4), border_radius=4)
            self.screen.blit(s, (ox + ex.tx * self.tile, oy + ex.ty * self.tile))

        for b in eng.bombs:
            cx = ox + b.tx * self.tile + self.tile // 2
            cy = oy + b.ty * self.tile + self.tile // 2
            pulse = int(4 * (1.0 - b.fuse_left / 2.5))
            pygame.draw.circle(self.screen, (30, 30, 30), (cx, cy), 12 + pulse // 2)
            pygame.draw.circle(self.screen, (240, 240, 240), (cx, cy - 2), 8)

        et = self.balance["enemy_types"]
        for a in eng.actors:
            if a.dead:
                continue
            cx = ox + int(a.tx * self.tile + self.tile // 2)
            cy = oy + int(a.ty * self.tile + self.tile // 2)
            if a.is_player:
                self._draw_penguin(cx, cy, (60, 100, 200) if a.id == "p1" else (200, 80, 120), a.invuln > 0)
            else:
                kind = a.ai_state.get("kind", "patrol")
                col = hex_color(et.get(kind, {}).get("color", "#888"))
                if a.id == "boss":
                    pygame.draw.rect(self.screen, col, pygame.Rect(cx - 16, cy - 16, 32, 32), border_radius=6)
                else:
                    pygame.draw.ellipse(self.screen, col, pygame.Rect(cx - 12, cy - 10, 24, 20))

        self._draw_hud(oy)
        if eng.screen == Screen.PAUSED:
            self._overlay("暂停 · P 继续")
        elif eng.screen == Screen.STAGE_CLEAR:
            self._overlay(eng.message + "  空格下一关")
        elif eng.screen == Screen.CONTINUE:
            self._overlay(eng.message + "  空格续关 / Esc 选关")
        elif eng.screen == Screen.GAME_OVER:
            self._overlay(eng.message + "  空格返回")

    def _draw_penguin(self, cx: int, cy: int, acc: tuple[int, int, int], blink: bool) -> None:
        if blink and int(pygame.time.get_ticks() / 120) % 2:
            return
        pygame.draw.ellipse(self.screen, (20, 25, 35), pygame.Rect(cx - 14, cy - 8, 28, 22))
        pygame.draw.ellipse(self.screen, (240, 248, 255), pygame.Rect(cx - 10, cy - 14, 20, 16))
        pygame.draw.circle(self.screen, (255, 255, 255), (cx - 4, cy - 10), 4)
        pygame.draw.circle(self.screen, (20, 25, 35), (cx - 3, cy - 10), 2)
        pygame.draw.polygon(self.screen, acc, [(cx - 6, cy + 6), (cx + 6, cy + 6), (cx, cy + 14)])

    def _draw_hud(self, play_oy: int) -> None:
        hud = self.eng.hud_text()
        y0 = play_oy + self.play_h + 8
        line = (
            f"{hud['world']}  难度 {hud['tier']}  时 {hud['time']}s  "
            f"命 {hud['lives_p1']}  弹 {hud['bomb_p1']}  火 {hud['fire_p1']}  敌 {hud['enemies']}"
        )
        surf = self.font.render(line, True, (230, 240, 255))
        self.screen.blit(surf, (16, y0))

    def _overlay(self, text: str) -> None:
        layer = pygame.Surface((self.w, self.h), pygame.SRCALPHA)
        layer.fill((0, 0, 0, 160))
        self.screen.blit(layer, (0, 0))
        surf = self.font_lg.render(text, True, (255, 255, 255))
        self.screen.blit(surf, (self.w // 2 - surf.get_width() // 2, self.h // 2 - 16))


def main() -> None:
    PenguinWarApp().run()


if __name__ == "__main__":
    main()