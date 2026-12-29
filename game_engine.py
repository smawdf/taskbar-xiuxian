from __future__ import annotations

import json
import random
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path


REALMS = [
    ("江湖杂役", 100),
    ("后天一重", 320),
    ("后天九重", 900),
    ("先天境", 2_400),
    ("练气境", 7_000),
    ("筑基境", 20_000),
    ("金丹境", 65_000),
    ("元婴境", 180_000),
    ("化神境", 520_000),
]

SECTS = {
    "青云宗": {"description": "正道剑修，点击运功收益提高。", "click": 2.0, "idle": 1.0},
    "百草谷": {"description": "丹道传承，离线收益和恢复速度提高。", "click": 1.0, "idle": 1.35},
    "天机阁": {"description": "推演天机，奇遇出现概率提高。", "click": 1.25, "idle": 1.1},
}


@dataclass
class GameState:
    name: str = "无名客"
    realm: int = 0
    cultivation: float = 0.0
    qi: float = 80.0
    silver: int = 120
    spirit_stones: int = 0
    manual_clicks: int = 0
    combo: int = 0
    best_combo: int = 0
    sect: str = "未入门"
    sect_rank: int = 0
    technique_level: int = 1
    body_level: int = 1
    cave_level: int = 0
    weapon_level: int = 0
    elixir: int = 2
    reputation: int = 0
    exploration_count: int = 0
    breakthrough_count: int = 0
    event_count: int = 0
    achievements: list[str] = field(default_factory=list)
    last_seen: float = field(default_factory=time.time)
    active_expedition_until: float = 0.0
    active_expedition_name: str = ""


class GameEngine:
    def __init__(self, save_path: Path):
        self.save_path = save_path
        self.state = self._load()
        self.log: list[str] = []
        self.last_practice_at = 0.0
        self.apply_offline_progress()

    def _load(self) -> GameState:
        try:
            data = json.loads(self.save_path.read_text(encoding="utf-8"))
            valid = {field.name for field in GameState.__dataclass_fields__.values()}
            return GameState(**{key: value for key, value in data.items() if key in valid})
        except (OSError, ValueError, TypeError):
            return GameState()

    @property
    def realm_name(self) -> str:
        return REALMS[min(self.state.realm, len(REALMS) - 1)][0]

    @property
    def max_cultivation(self) -> int:
        return REALMS[min(self.state.realm, len(REALMS) - 1)][1]

    @property
    def sect_bonus(self) -> dict[str, float]:
        return SECTS.get(self.state.sect, {"click": 1.0, "idle": 1.0})

    @property
    def click_power(self) -> int:
        return max(1, int((4 + self.state.technique_level * 2 + self.state.weapon_level) * self.sect_bonus["click"]))

    @property
    def next_practice_gain(self) -> int:
        combo = self.state.combo + 1 if time.time() - self.last_practice_at < 1.0 else 1
        return max(1, int(self.click_power * min(2.5, 1 + combo * 0.08)))

    @property
    def idle_rate(self) -> float:
        return max(1.0, (1 + self.state.realm * 1.8 + self.state.technique_level * 0.9 + self.state.cave_level * 3) * self.sect_bonus["idle"])

    @property
    def breakthrough_cost(self) -> int:
        return max(20, 25 + self.state.realm * 40)

    def save(self) -> None:
        self.state.last_seen = time.time()
        self.save_path.parent.mkdir(parents=True, exist_ok=True)
        self.save_path.write_text(json.dumps(asdict(self.state), ensure_ascii=False, indent=2), encoding="utf-8")

    def _add_log(self, message: str) -> str:
        self.log.insert(0, message)
        self.log = self.log[:30]
        return message

    def apply_offline_progress(self) -> int:
        elapsed = max(0, min(8 * 60 * 60, int(time.time() - self.state.last_seen)))
        if elapsed < 3:
            return 0
        gain = int(elapsed * self.idle_rate)
        self.state.qi += gain
        self.state.cultivation += int(gain * 0.72)
        self._add_log(f"闭关 {elapsed // 60} 分钟，获得 {gain} 点灵气")
        self._check_breakthrough(auto=True)
        self.save()
        return gain

    def tick(self, seconds: int = 1) -> None:
        self.state.qi += self.idle_rate * seconds
        self.state.cultivation += self.idle_rate * 0.72 * seconds
        self.state.silver += int(self.state.cave_level * seconds * 0.15)
        self._check_breakthrough(auto=True)

    def practice(self) -> int:
        now = time.time()
        if now - self.last_practice_at < 1.0:
            self.state.combo += 1
        else:
            self.state.combo = 1
        self.state.last_seen = now
        self.last_practice_at = now
        self.state.manual_clicks += 1
        self.state.best_combo = max(self.state.best_combo, self.state.combo)
        combo_bonus = min(2.5, 1 + self.state.combo * 0.08)
        gain = max(1, int(self.click_power * combo_bonus))
        self.state.qi += gain
        self.state.cultivation += gain * 0.65
        self._check_breakthrough(auto=False)
        if self.state.combo in (5, 10, 20):
            self.state.reputation += self.state.combo
            self._add_log(f"连击 {self.state.combo} 次，心神通明，获得声望")
        return gain

    def _check_breakthrough(self, auto: bool) -> bool:
        if self.state.realm >= len(REALMS) - 1 or self.state.cultivation < self.max_cultivation:
            return False
        self.state.cultivation -= self.max_cultivation
        self.state.realm += 1
        self.state.breakthrough_count += 1
        self.state.qi += self.breakthrough_cost
        message = f"突破成功，进入{self.realm_name}！"
        if auto:
            message = "闭关中，" + message
        self._add_log(message)
        if "初入先天" not in self.state.achievements and self.state.realm >= 3:
            self.state.achievements.append("初入先天")
        return True

    def breakthrough(self) -> bool:
        if self.state.cultivation < self.max_cultivation:
            self._add_log("修为尚未圆满，继续运功吧")
            return False
        return self._check_breakthrough(auto=False)

    def upgrade(self, item: str) -> tuple[bool, str]:
        costs = {
            "technique": ("technique_level", self.state.technique_level * 110, "功法"),
            "body": ("body_level", self.state.body_level * 150, "炼体"),
            "cave": ("cave_level", (self.state.cave_level + 1) * 240, "洞府"),
            "weapon": ("weapon_level", (self.state.weapon_level + 1) * 180, "兵器"),
        }
        if item not in costs:
            return False, "未知升级"
        field_name, cost, label = costs[item]
        if self.state.silver < cost:
            return False, f"银两不足，需要 {cost} 两"
        self.state.silver -= cost
        setattr(self.state, field_name, getattr(self.state, field_name) + 1)
        self._add_log(f"{label}提升至 {getattr(self.state, field_name)} 级")
        return True, f"{label}升级成功"

    def choose_sect(self, sect: str) -> tuple[bool, str]:
        if self.state.sect != "未入门":
            return False, "你已经加入门派，可以在门派面板改投他门"
        if sect not in SECTS:
            return False, "没有这个门派"
        self.state.sect = sect
        self.state.reputation += 30
        self._add_log(f"你加入了{sect}，修炼路线已经改变")
        return True, f"已加入{sect}"

    def explore(self) -> tuple[bool, str]:
        now = time.time()
        if self.state.active_expedition_until > now:
            remain = int(self.state.active_expedition_until - now)
            return False, f"探险还在进行，剩余 {remain} 秒"
        duration = random.choice([45, 70, 100])
        self.state.active_expedition_until = now + duration
        self.state.active_expedition_name = random.choice(["青竹林寻药", "黑风寨探路", "古剑冢寻宝", "落霞镇护镖"])
        self._add_log(f"出发前往{self.state.active_expedition_name}")
        return True, f"已派出队伍，{duration} 秒后回来"

    def finish_expedition(self) -> str | None:
        if self.state.active_expedition_until <= 0 or time.time() < self.state.active_expedition_until:
            return None
        self.state.active_expedition_until = 0
        self.state.exploration_count += 1
        luck = random.random() + self.state.realm * 0.025 + (0.1 if self.state.sect == "天机阁" else 0)
        if luck > 0.82:
            reward = random.choice(["残页·太虚剑意", "上品灵石", "神秘丹方"])
            self.state.spirit_stones += 2
            self.state.reputation += 15
            message = f"探险归来，发现{reward}，获得声望和灵石"
        elif luck > 0.42:
            silver = 80 + self.state.realm * 30
            self.state.silver += silver
            self.state.elixir += 1
            message = f"探险归来，获得 {silver} 两银子和一枚丹药"
        else:
            message = "探险归来，虽然没有宝物，但见识增长了"
            self.state.reputation += 5
        self.state.event_count += 1
        self._add_log(message)
        return message

    def use_elixir(self) -> tuple[bool, str]:
        if self.state.elixir <= 0:
            return False, "没有丹药了"
        self.state.elixir -= 1
        gain = 100 + self.state.realm * 60
        self.state.qi += gain
        self.state.cultivation += gain // 2
        self._check_breakthrough(auto=False)
        return True, f"服下丹药，获得 {gain} 点灵气"

    def status_line(self) -> str:
        return f"{self.realm_name}  修为 {int(self.state.cultivation)}/{self.max_cultivation}  灵气 {int(self.state.qi)}"
