"""企鹅战士 · 纯逻辑（无 pygame）。"""
from __future__ import annotations

import json
import math
import random
from dataclasses import dataclass, field
from enum import Enum, auto
from pathlib import Path
from typing import Any

BALANCE_PATH = Path(__file__).resolve().parent / "balance.json"


def load_balance() -> dict[str, Any]:
    with open(BALANCE_PATH, encoding="utf-8") as f:
        return json.load(f)


class Tile(int, Enum):
    EMPTY = 0
    HARD = 1
    SOFT = 2
    TRAP = 3


class ItemKind(str, Enum):
    BOMB_UP = "bomb_up"
    FIRE_UP = "fire_up"
    SPEED_UP = "speed_up"


class Screen(str, Enum):
    STAGE_SELECT = "stage_select"
    PLAYING = "playing"
    PAUSED = "paused"
    STAGE_CLEAR = "stage_clear"
    GAME_OVER = "game_over"
    CONTINUE = "continue"


@dataclass
class ExplosionCell:
    tx: int
    ty: int
    time_left: float


@dataclass
class Bomb:
    id: int
    tx: int
    ty: int
    owner: str
    fuse_left: float
    fire_range: int
    pierce: bool = False


@dataclass
class Item:
    tx: int
    ty: int
    kind: ItemKind


@dataclass
class Actor:
    id: str
    tx: float
    ty: float
    lives: int
    bomb_limit: int
    fire_range: int
    speed_mul: float
    bombs_placed: int = 0
    bomb_cd: float = 0.0
    invuln: float = 0.0
    is_player: bool = True
    hp: float = 1.0
    ai: str | None = None
    ai_state: dict[str, Any] = field(default_factory=dict)
    dead: bool = False
    facing: tuple[int, int] = (0, 1)

    @property
    def cx(self) -> int:
        return int(round(self.tx))

    @property
    def cy(self) -> int:
        return int(round(self.ty))


@dataclass
class Session:
    cleared_worlds: set[int] = field(default_factory=set)
    two_player: bool = False
    continue_used: bool = False


@dataclass
class LevelMeta:
    world_id: int
    stage: int
    tier_star: int
    world_name: str
    is_boss: bool


class PenguinWarEngine:
    DIR4 = ((0, -1), (0, 1), (-1, 0), (1, 0))

    def __init__(self, balance: dict[str, Any] | None = None, seed: int | None = None):
        self.balance = balance or load_balance()
        g = self.balance["grid"]
        self.cols, self.rows = g["cols"], g["rows"]
        self.rng = random.Random(seed)
        self.session = Session()
        self.screen = Screen.STAGE_SELECT
        self.tiles: list[list[Tile]] = []
        self.items: list[Item] = []
        self.bombs: list[Bomb] = []
        self.explosions: list[ExplosionCell] = []
        self.actors: list[Actor] = []
        self.meta = LevelMeta(1, 1, 1, "", False)
        self.time_left = 300.0
        self._bomb_id = 0
        self.message = ""
        self.pending_world: int | None = None
        self.cursor_world = 1

    def tier_for_next_pick(self) -> int:
        cleared = len(self.session.cleared_worlds)
        return min(7, max(1, cleared + 1))

    def tier_row(self, star: int) -> dict[str, Any]:
        rows = self.balance["difficulty_tiers"]
        return rows[min(star, len(rows)) - 1]

    def world_row(self, world_id: int) -> dict[str, Any]:
        for w in self.balance["worlds"]:
            if w["id"] == world_id:
                return w
        return self.balance["worlds"][0]

    def start_world(self, world_id: int, stage: int = 1) -> None:
        star = self.tier_for_next_pick()
        self._build_level(world_id, stage, star)
        self.screen = Screen.PLAYING
        self.message = ""

    def select_world(self, world_id: int) -> None:
        self.pending_world = world_id
        self.start_world(world_id, 1)

    def _build_level(self, world_id: int, stage: int, star: int) -> None:
        world = self.world_row(world_id)
        tier = self.tier_row(star)
        self.meta = LevelMeta(
            world_id=world_id,
            stage=stage,
            tier_star=star,
            world_name=world["name"],
            is_boss=(stage == 3),
        )
        self.time_left = float(tier["time_limit_sec"])
        seed_mix = world_id * 100 + stage * 10 + star
        self.rng.seed(seed_mix)
        self.tiles = [[Tile.EMPTY for _ in range(self.cols)] for _ in range(self.rows)]
        self.items.clear()
        self.bombs.clear()
        self.explosions.clear()
        self.actors.clear()
        self._bomb_id = 0

        lg = self.balance["level_gen"]
        density = lg["soft_brick_base_density"] * tier["soft_density_mul"]

        for y in range(self.rows):
            for x in range(self.cols):
                if y == 0 or x == 0 or y == self.rows - 1 or x == self.cols - 1:
                    self.tiles[y][x] = Tile.HARD
                elif x % 2 == 0 and y % 2 == 0:
                    self.tiles[y][x] = Tile.HARD

        spawns = [(1, 1), (self.cols - 2, 1), (1, self.rows - 2), (self.cols - 2, self.rows - 2)]
        safe = set()
        for sx, sy in spawns:
            for dx, dy in ((0, 0), (1, 0), (0, 1), (-1, 0), (0, -1)):
                safe.add((sx + dx, sy + dy))

        for y in range(1, self.rows - 1):
            for x in range(1, self.cols - 1):
                if self.tiles[y][x] != Tile.EMPTY:
                    continue
                if (x, y) in safe:
                    continue
                if self.rng.random() < lg["trap_density"] * tier.get("soft_density_mul", 1.0):
                    self.tiles[y][x] = Tile.TRAP
                elif self.rng.random() < density:
                    self.tiles[y][x] = Tile.SOFT

        pb = self.balance["player"]
        p1 = Actor("p1", 1.0, 1.0, pb["lives"], 1, 1, 1.0, is_player=True)
        self.actors.append(p1)
        if self.session.two_player:
            p2 = Actor("p2", float(self.cols - 2), float(self.rows - 2), pb["lives"], 1, 1, 1.0, is_player=True)
            self.actors.append(p2)

        stage_cfg = self.balance["stage_enemy_base"][stage - 1]
        count = max(1, int(round(stage_cfg["count"] * tier["enemy_count_mul"])))
        if self.session.two_player:
            count = int(round(count * 1.25))

        bias = world["enemy_bias"]
        et = self.balance["enemy_types"]
        spawn_pts = [(c, r) for c in range(1, self.cols - 1) for r in range(1, self.rows - 1) if self._walkable(c, r)]
        self.rng.shuffle(spawn_pts)
        used = {(a.cx, a.cy) for a in self.actors}

        for i in range(count):
            if not spawn_pts:
                break
            tx, ty = spawn_pts.pop()
            while (tx, ty) in used and spawn_pts:
                tx, ty = spawn_pts.pop()
            kind = bias[min(i, len(bias) - 1)]
            spec = et[kind]
            hp = spec["hp"] * stage_cfg["hp_mul"] * (1.15 if star >= 5 else 1.0)
            spd = spec["speed"] * tier["enemy_speed_mul"]
            enemy = Actor(
                f"e{i}",
                float(tx),
                float(ty),
                1,
                1,
                1,
                spd / pb["speed_base"],
                is_player=False,
                hp=hp,
                ai=spec["ai"],
            )
            enemy.ai_state = {"patrol_dir": self.rng.choice(self.DIR4), "bomb_cd": 0.0, "kind": kind}
            self.actors.append(enemy)
            used.add((tx, ty))

        if self.meta.is_boss and self.actors:
            boss = max((a for a in self.actors if not a.is_player), key=lambda a: a.hp, default=None)
            if boss:
                boss.hp *= 2.2
                boss.fire_range = 2
                boss.bomb_limit = 2
                boss.speed_mul *= 0.85
                boss.id = "boss"

    def _walkable(self, tx: int, ty: int, ignore_soft: bool = False) -> bool:
        if tx < 0 or ty < 0 or tx >= self.cols or ty >= self.rows:
            return False
        t = self.tiles[ty][tx]
        if t == Tile.HARD:
            return False
        if t == Tile.SOFT and not ignore_soft:
            return False
        if any(b.tx == tx and b.ty == ty for b in self.bombs):
            return False
        return True

    def tile_at(self, tx: int, ty: int) -> Tile:
        if 0 <= tx < self.cols and 0 <= ty < self.rows:
            return self.tiles[ty][tx]
        return Tile.HARD

    def try_place_bomb(self, actor: Actor) -> bool:
        if actor.dead or actor.bombs_placed >= actor.bomb_limit or actor.bomb_cd > 0:
            return False
        tx, ty = actor.cx, actor.cy
        if any(b.tx == tx and b.ty == ty for b in self.bombs):
            return False
        tier = self.tier_row(self.meta.tier_star)
        fuse = self.balance["meta"]["bomb_fuse_sec"] * tier["fuse_mul"]
        self._bomb_id += 1
        self.bombs.append(
            Bomb(self._bomb_id, tx, ty, actor.id, fuse, actor.fire_range)
        )
        actor.bombs_placed += 1
        actor.bomb_cd = self.balance["player"]["bomb_cooldown_sec"]
        return True

    def _detonate(self, bomb: Bomb) -> None:
        if bomb not in self.bombs:
            return
        self.bombs.remove(bomb)
        owner = self._actor_by_id(bomb.owner)
        if owner:
            owner.bombs_placed = max(0, owner.bombs_placed - 1)

        cells = {(bomb.tx, bomb.ty)}
        for dx, dy in self.DIR4:
            for step in range(1, bomb.fire_range + 1):
                nx, ny = bomb.tx + dx * step, bomb.ty + dy * step
                t = self.tile_at(nx, ny)
                if t == Tile.HARD:
                    break
                cells.add((nx, ny))
                other = next((b for b in self.bombs if b.tx == nx and b.ty == ny), None)
                if other:
                    self._detonate(other)
                if t == Tile.SOFT:
                    self._destroy_soft(nx, ny)
                    break

        dur = 0.45
        for cx, cy in cells:
            self.explosions.append(ExplosionCell(cx, cy, dur))
            self._hurt_at(cx, cy)

    def _destroy_soft(self, tx: int, ty: int) -> None:
        if self.tiles[ty][tx] != Tile.SOFT:
            return
        self.tiles[ty][tx] = Tile.EMPTY
        tier = self.tier_row(self.meta.tier_star)
        drop_mul = tier["item_drop_mul"]
        items_cfg = self.balance["items"]
        roll = self.rng.random()
        kind = None
        if roll < items_cfg["bomb_up"]["chance_on_soft"] * drop_mul:
            kind = ItemKind.BOMB_UP
        elif roll < (items_cfg["bomb_up"]["chance_on_soft"] + items_cfg["fire_up"]["chance_on_soft"]) * drop_mul:
            kind = ItemKind.FIRE_UP
        elif roll < (
            items_cfg["bomb_up"]["chance_on_soft"]
            + items_cfg["fire_up"]["chance_on_soft"]
            + items_cfg["speed_up"]["chance_on_soft"]
        ) * drop_mul:
            kind = ItemKind.SPEED_UP
        if kind:
            self.items.append(Item(tx, ty, kind))

    def _hurt_at(self, tx: int, ty: int) -> None:
        for a in self.actors:
            if a.dead:
                continue
            if a.cx == tx and a.cy == ty:
                self._damage_actor(a)

    def _damage_actor(self, a: Actor) -> None:
        if a.invuln > 0:
            return
        if a.is_player:
            a.lives -= 1
            a.invuln = self.balance["player"]["invuln_after_hit_sec"]
            if a.lives <= 0:
                a.dead = True
        else:
            a.hp -= 1
            if a.hp <= 0:
                a.dead = True

    def _actor_by_id(self, aid: str) -> Actor | None:
        for a in self.actors:
            if a.id == aid:
                return a
        return None

    def _living_enemies(self) -> list[Actor]:
        return [a for a in self.actors if not a.is_player and not a.dead]

    def _living_players(self) -> list[Actor]:
        return [a for a in self.actors if a.is_player and not a.dead]

    def apply_input(self, action: str, player: str = "p1") -> None:
        if self.screen == Screen.STAGE_SELECT:
            if action == "left":
                self.cursor_world = max(1, self.cursor_world - 1)
            elif action == "right":
                self.cursor_world = min(7, self.cursor_world + 1)
            elif action == "confirm":
                self.select_world(self.cursor_world)
            elif action == "toggle_2p":
                self.session.two_player = not self.session.two_player
            return

        if self.screen == Screen.PAUSED and action == "pause":
            self.screen = Screen.PLAYING
            return
        if self.screen == Screen.PAUSED:
            return

        if self.screen == Screen.STAGE_CLEAR and action == "confirm":
            if self.meta.stage < 3:
                self.start_world(self.meta.world_id, self.meta.stage + 1)
            else:
                self.session.cleared_worlds.add(self.meta.world_id)
                self.screen = Screen.STAGE_SELECT
            return

        if self.screen == Screen.CONTINUE:
            if action == "confirm" and not self.session.continue_used:
                pb = self.balance["player"]
                for p in self.actors:
                    if p.is_player:
                        p.dead = False
                        p.lives = pb["continue_lives"]
                        p.invuln = 3.0
                self.session.continue_used = True
                self.screen = Screen.PLAYING
            elif action == "cancel":
                self.screen = Screen.STAGE_SELECT
            return

        if self.screen == Screen.GAME_OVER and action == "confirm":
            self.screen = Screen.STAGE_SELECT
            return

        if self.screen != Screen.PLAYING:
            return

        if action == "pause":
            self.screen = Screen.PAUSED
            return
        if action == "back":
            self.screen = Screen.STAGE_SELECT
            return
        if action == "bomb":
            actor = self._actor_by_id(player)
            if actor:
                self.try_place_bomb(actor)
            return

        actor = self._actor_by_id(player)
        if not actor or actor.dead:
            return
        moves = {
            "up": (0, -1),
            "down": (0, 1),
            "left": (-1, 0),
            "right": (1, 0),
        }
        if action in moves:
            actor.facing = moves[action]
            actor.ai_state["move"] = action

    def update(self, dt: float) -> None:
        if self.screen not in (Screen.PLAYING, Screen.PAUSED):
            return
        if self.screen == Screen.PAUSED:
            return

        self.time_left -= dt
        if self.time_left <= 0:
            self._on_players_dead()
            return

        for b in list(self.bombs):
            b.fuse_left -= dt
            if b.fuse_left <= 0:
                self._detonate(b)

        for ex in self.explosions:
            ex.time_left -= dt
        self.explosions = [e for e in self.explosions if e.time_left > 0]

        pb = self.balance["player"]
        base_speed = pb["speed_base"]
        tier = self.tier_row(self.meta.tier_star)

        for a in self.actors:
            if a.bomb_cd > 0:
                a.bomb_cd -= dt
            if a.invuln > 0:
                a.invuln -= dt

        for a in self.actors:
            if a.dead:
                continue
            if a.is_player:
                move_key = a.ai_state.pop("move", None)
                if move_key:
                    self._move_actor(a, move_key, base_speed, dt)
                self._collect_items(a)
                if self.tile_at(a.cx, a.cy) == Tile.TRAP:
                    self._damage_actor(a)
            else:
                self._update_enemy_ai(a, base_speed, tier, dt)
                self._collect_items(a)

        if not self._living_enemies():
            self.screen = Screen.STAGE_CLEAR
            self.message = "关卡完成！"
        elif not self._living_players():
            self._on_players_dead()

    def _on_players_dead(self) -> None:
        if not self.session.continue_used:
            self.screen = Screen.CONTINUE
            self.message = "生命耗尽 · 续关？"
        else:
            self.screen = Screen.GAME_OVER
            self.message = "游戏结束"

    def _move_actor(self, a: Actor, direction: str, base_speed: float, dt: float) -> None:
        mapping = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}
        dx, dy = mapping[direction]
        speed = base_speed * min(a.speed_mul, self.balance["player"]["speed_max_mul"])
        nx = a.tx + dx * speed * dt
        ny = a.ty + dy * speed * dt
        self._resolve_move(a, nx, ny)

    def _resolve_move(self, a: Actor, nx: float, ny: float) -> None:
        tx, ty = int(round(nx)), int(round(ny))
        ox, oy = a.cx, a.cy
        if self._walkable(tx, oy) and not self._blocked_by_actor(tx, oy, a):
            a.tx, a.ty = nx, ny
            return
        if abs(nx - a.tx) > abs(ny - a.ty):
            if self._walkable(tx, oy) and not self._blocked_by_actor(tx, oy, a):
                a.tx = nx
            elif self._walkable(ox, int(round(ny))) and not self._blocked_by_actor(ox, int(round(ny)), a):
                a.ty = ny
        else:
            if self._walkable(ox, ty) and not self._blocked_by_actor(ox, ty, a):
                a.ty = ny
            elif self._walkable(int(round(nx)), oy) and not self._blocked_by_actor(int(round(nx)), oy, a):
                a.tx = nx

    def _blocked_by_actor(self, tx: int, ty: int, self_actor: Actor) -> bool:
        for o in self.actors:
            if o is self_actor or o.dead:
                continue
            if o.cx == tx and o.cy == ty:
                return True
        return False

    def _collect_items(self, a: Actor) -> None:
        if a.dead:
            return
        pb = self.balance["player"]
        for it in list(self.items):
            if it.tx == a.cx and it.ty == a.cy:
                if it.kind == ItemKind.BOMB_UP:
                    a.bomb_limit = min(pb["bomb_max"], a.bomb_limit + 1)
                elif it.kind == ItemKind.FIRE_UP:
                    a.fire_range = min(pb["fire_max"], a.fire_range + 1)
                elif it.kind == ItemKind.SPEED_UP:
                    a.speed_mul = min(pb["speed_max_mul"], a.speed_mul * 1.12)
                self.items.remove(it)

    def _update_enemy_ai(self, a: Actor, base_speed: float, tier: dict, dt: float) -> None:
        st = a.ai_state
        st["bomb_cd"] = st.get("bomb_cd", 0.0) - dt
        players = self._living_players()
        target = None
        if players:
            target = min(players, key=lambda p: (p.tx - a.tx) ** 2 + (p.ty - a.ty) ** 2)

        if a.ai == "patrol":
            dx, dy = st["patrol_dir"]
            nx, ny = a.tx + dx * base_speed * a.speed_mul * dt, a.ty + dy * base_speed * a.speed_mul * dt
            if not self._walkable(int(round(nx)), int(round(a.ty))) or self._blocked_by_actor(int(round(nx)), int(round(a.ty)), a):
                st["patrol_dir"] = self.rng.choice(self.DIR4)
            else:
                self._resolve_move(a, nx, a.ty)
            if not self._walkable(int(round(a.tx)), int(round(ny))) or self._blocked_by_actor(int(round(a.tx)), int(round(ny)), a):
                st["patrol_dir"] = self.rng.choice(self.DIR4)
            else:
                self._resolve_move(a, a.tx, ny)

        elif a.ai == "chase" and target:
            self._chase_toward(a, target, base_speed, dt)
        elif a.ai == "bomber" and target:
            self._chase_toward(a, target, base_speed, dt)
            chance = 0.35 * tier["ai_bomb_chance_mul"]
            if st["bomb_cd"] <= 0 and self.rng.random() < chance * dt:
                et = self.balance["enemy_types"]["bomber"]
                if self.try_place_bomb(a):
                    st["bomb_cd"] = et.get("bomb_cd", 3.5)

        if self.tile_at(a.cx, a.cy) == Tile.TRAP:
            self._damage_actor(a)

    def _chase_toward(self, a: Actor, target: Actor, base_speed: float, dt: float) -> None:
        dx = target.tx - a.tx
        dy = target.ty - a.ty
        if abs(dx) > abs(dy):
            direction = "right" if dx > 0 else "left"
        else:
            direction = "down" if dy > 0 else "up"
        self._move_actor(a, direction, base_speed, dt)

    def hud_text(self) -> dict[str, Any]:
        p1 = self._actor_by_id("p1")
        tier = self.tier_row(self.meta.tier_star)
        return {
            "world": f"{self.meta.world_name} - {self.meta.stage}/3",
            "tier": tier["label"],
            "time": max(0, int(math.ceil(self.time_left))),
            "lives_p1": p1.lives if p1 else 0,
            "bomb_p1": f"{p1.bombs_placed}/{p1.bomb_limit}" if p1 else "-",
            "fire_p1": p1.fire_range if p1 else 1,
            "enemies": len(self._living_enemies()),
            "cleared_worlds": len(self.session.cleared_worlds),
            "two_player": self.session.two_player,
        }


def run_headless_smoke(ticks: int = 120) -> bool:
    """无头冒烟：选关→放弹几步。"""
    eng = PenguinWarEngine(seed=42)
    eng.apply_input("confirm")
    for _ in range(ticks):
        eng.apply_input("right", "p1")
        eng.apply_input("bomb", "p1")
        eng.update(1 / 60)
    return eng.screen in (Screen.PLAYING, Screen.STAGE_CLEAR, Screen.CONTINUE, Screen.GAME_OVER)


if __name__ == "__main__":
    ok = run_headless_smoke()
    print("smoke:", "ok" if ok else "fail")