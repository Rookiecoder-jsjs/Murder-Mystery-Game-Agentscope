"""剧本杀数据模型 - 定义游戏数据结构"""

from dataclasses import dataclass, field, asdict
from typing import Optional
from enum import Enum
import uuid
from datetime import datetime


class ClueStatus(Enum):
    """线索状态"""
    OWNED = "owned"              # 已获得
    AVAILABLE = "available"       # 可搜证（未分配）
    SCENE_PUBLIC = "scene_public"  # 场景公开


@dataclass
class ClueBoardEntry:
    """线索看板上的一条记录"""
    clue: "ClueData"
    status: ClueStatus


@dataclass
class ClueBoard:
    """线索看板"""
    owned: tuple[ClueBoardEntry, ...] = field(default_factory=tuple)
    available: tuple[ClueBoardEntry, ...] = field(default_factory=tuple)
    scene_public: tuple[ClueBoardEntry, ...] = field(default_factory=tuple)


@dataclass
class CaseData:
    """案件信息"""
    title: str                          # 案件名称
    background: str                     # 故事背景
    victim: str                        # 死者
    crime: str                         # 犯罪描述
    true_killer: str                   # 真凶ID
    motive: str                        # 动机
    location: str = ""                 # 地点
    time: str = ""                     # 时间


@dataclass
class ClueData:
    """线索信息"""
    id: str
    content: str                       # 线索内容
    type: str                          # physical/ testimony/ document
    holder_id: str                     # 持有者ID
    reveal_to_all: bool = False        # 是否公开
    required_clue_id: Optional[str] = None  # 前置线索ID（需要先获得此线索才能解锁）


@dataclass
class ScriptCharacter:
    """剧本杀角色"""
    id: str
    name: str
    public_identity: str               # 公开身份
    secret: str                        # 隐藏秘密
    is_killer: bool = False            # 是否凶手
    clues: list[str] = field(default_factory=list)  # 持有的线索ID
    alibi: str = ""                    # 不在场证明
    dialogue_style: str = ""            # 说话风格
    backstory: str = ""                 # 人物背景故事
    relationship_with_victim: str = ""  # 与受害者关系
    motive: str = ""                   # 作案动机（凶手才有）
    appearance: str = ""               # 外貌特征


@dataclass
class StoryArchive:
    """故事存档 - 保存完整故事，可多次加载游玩"""
    id: str                            # UUID，文件名
    created_at: str                    # 创建时间
    topic: str                         # 原始主题
    title: str                         # 故事标题
    case: CaseData                     # 案件信息（含真相）
    characters: list[ScriptCharacter]   # 所有角色（含隐藏身份）
    clues: list[ClueData]              # 所有线索
    story_content: str                 # 完整故事文本（背景、人物关系、真相）

    def to_dict(self) -> dict:
        """转换为字典用于JSON序列化"""
        return {
            "id": self.id,
            "created_at": self.created_at,
            "topic": self.topic,
            "title": self.title,
            "case": asdict(self.case),
            "characters": [asdict(c) for c in self.characters],
            "clues": [asdict(c) for c in self.clues],
            "story_content": self.story_content
        }

    @classmethod
    def from_dict(cls, data: dict) -> "StoryArchive":
        """从字典加载"""
        return cls(
            id=data["id"],
            created_at=data["created_at"],
            topic=data["topic"],
            title=data["title"],
            case=CaseData(**data["case"]),
            characters=[ScriptCharacter(**c) for c in data["characters"]],
            clues=[ClueData(**c) for c in data["clues"]],
            story_content=data["story_content"]
        )

    @staticmethod
    def generate_id() -> str:
        """生成新的存档ID"""
        return str(uuid.uuid4())

    @staticmethod
    def generate_timestamp() -> str:
        """生成时间戳"""
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def get_clue(self, clue_id: str) -> Optional["ClueData"]:
        """根据ID获取线索"""
        for clue in self.clues:
            if clue.id == clue_id:
                return clue
        return None

    def get_character(self, character_id: str) -> Optional["ScriptCharacter"]:
        """根据ID获取角色"""
        for char in self.characters:
            if char.id == character_id:
                return char
        return None

    def get_character_id_by_name(self, name: str) -> Optional[str]:
        """通过名字查找角色ID"""
        for char in self.characters:
            if char.name == name:
                return char.id
        return None


@dataclass
class PlayerState:
    """玩家状态（游戏过程中）"""
    character_id: str                  # 角色ID
    is_alive: bool = True              # 是否存活
    accusation_points: int = 1         # 指认次数（整局1次）
    known_clues: list[str] = field(default_factory=list)  # 已获得的线索ID
    has_accused: bool = False          # 是否已指认过
    vote: Optional[str] = None         # 当前投票目标


@dataclass
class GameState:
    """游戏状态"""
    story_id: str                      # 故事ID
    phase: str = "introduction"        # 当前阶段
    turn: int = 0                      # 当前回合
    round: int = 1                     # 当前轮次
    max_rounds: int = 5                # 最大讨论轮数
    investigation_count: int = 0        # 搜证次数
    min_investigation_rounds: int = 2  # 最少搜证轮数
    player_states: dict[str, PlayerState] = field(default_factory=dict)  # 玩家状态
    eliminated_id: Optional[str] = None # 被淘汰的角色ID
    votes_record: list[dict] = field(default_factory=list)  # 投票记录
    discussion_history: list[str] = field(default_factory=list)  # 讨论历史
    game_ended: bool = False           # 游戏是否结束
    winner: Optional[str] = None        # 胜利方 ("good", "killer", None)
    reveal_triggered: bool = False     # 是否触发真相揭晓
