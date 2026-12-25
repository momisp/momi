# 企鹅战士 · 音频 R1 接入说明

见流水线输出「音频评审 · 第 1 轮」。开发在 `main.py` / `engine.py` 挂接点：

| 时机 | `audio.play(...)` |
|------|-------------------|
| 选关移动 | `ui_select` |
| 确认开局 / 下一关 | `ui_confirm` |
| Esc 返回 | `ui_back` |
| P 暂停 | `ui_pause` |
| `try_place_bomb` 成功 | `bomb_place` |
| `_detonate` 首格 | `explode`；连锁第二颗起 `explode_chain` |
| `_destroy_soft` | `brick_break` |
| `_collect_items` | `item_pickup` |
| `_damage_actor` 玩家 | `player_hurt` |
| 敌人死亡 | `enemy_die` |
| 陷阱 | `trap_hit` |
| `STAGE_CLEAR` | `stage_clear` |
| `GAME_OVER` | `game_over` |
| 倒计时 &lt; 30s 每秒至多 1 次 | `time_warning` |

快捷键建议：`M` 静音（`audio.toggle_mute()`）。