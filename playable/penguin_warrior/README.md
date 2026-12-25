# 企鹅战士 · Penguin Warrior

俯视角延迟炸弹动作：7 大关自由选关、按已通关数动态难度（★1～★7）、单人 + 本地双人。

## 启动

```bash
cd modes/penguin_warrior
python main.py
```

或从仓库根目录：

```bash
python modes/penguin_warrior/main.py
```

## 操作

| 模式 | 移动 | 放弹 | 暂停 | 返回选关 |
|------|------|------|------|----------|
| 单人 P1 | WASD / 方向键 | 空格 | P | Esc |
| 双人 P2 | 方向键 | 回车 | P | Esc |

选关：← → 切换大关，空格/回车开始，`2` 开关双人。

## 逻辑与数值

- `engine.py`：网格、炸弹引信/十字爆炸/连锁、敌人 AI、胜负与续关（无 pygame）
- `balance.json`：7 主题大关、难度档、敌人与掉落

无头冒烟：

```bash
python engine.py
```

## 依赖

Python 3.10+，`pygame` 2.x。