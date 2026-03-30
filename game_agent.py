# -*- coding: utf-8 -*-
"""剧本杀 AI 角色 Agent - 基于 AgentScope ReActAgent"""

import re
from typing import Any, Optional
from pydantic import BaseModel

from agentscope.agent import ReActAgent
from agentscope.message import Msg
from agentscope.model import DashScopeChatModel
from agentscope.memory import InMemoryMemory
from agentscope.formatter import DashScopeMultiAgentFormatter

from models import ScriptCharacter, ClueData
from prompts import (
    build_introduction_prompt,
    build_investigation_prompt,
    build_discussion_prompt,
    build_voting_prompt,
    format_clues_text,
    format_characters_info,
    format_discussion_history,
)


class VoteModel(BaseModel):
    """投票结构化输出模型"""
    vote: str
    reasoning: str


def get_vote_model(char_names: list[str]) -> type[BaseModel]:
    """动态创建投票模型

    Args:
        char_names: 角色名字列表
    """
    class DynamicVoteModel(BaseModel):
        vote: str
        reasoning: str

    return DynamicVoteModel


class ScriptCharacterAgent(ReActAgent):
    """剧本杀 AI 角色 - 基于 ReActAgent"""

    def __init__(
        self,
        name: str,
        character_data: dict,
        model: DashScopeChatModel,
        archive=None,
        game_state=None,
        **kwargs
    ):
        self.name = name
        self.character_data = character_data
        self.archive = archive
        self.game_state = game_state

        sys_prompt = self._build_prompt(character_data, "introduction")

        super().__init__(
            name=name,
            sys_prompt=sys_prompt,
            model=model,
            memory=InMemoryMemory(),
            formatter=DashScopeMultiAgentFormatter(),
            **kwargs
        )

        # 禁用 AgentScope 内置的控制台输出，由我们手动控制输出
        self._disable_console_output = True

    def _build_prompt(self, char_data: dict, phase: str, known_clues: list = None) -> str:
        """根据角色数据和阶段构建系统提示词

        Args:
            char_data: 角色数据字典
            phase: 当前阶段
            known_clues: 已知的线索列表
        """
        char = ScriptCharacter(**char_data) if isinstance(char_data, dict) else char_data

        other_chars_info = format_characters_info(self.archive.characters, exclude_id=char.id) if self.archive else ""
        known_clues_text = format_clues_text(known_clues) if known_clues else "无"

        revealed_clues = []
        if self.archive:
            revealed_clues = [c for c in self.archive.clues if c.reveal_to_all]
        revealed_text = format_clues_text(revealed_clues)

        discussion_summary = ""
        if self.game_state:
            discussion_summary = format_discussion_history(self.game_state.discussion_history)

        if phase == "introduction":
            return build_introduction_prompt(char, other_chars_info)
        elif phase == "investigation":
            return build_investigation_prompt(char, known_clues_text, revealed_text, other_chars_info)
        elif phase == "discussion":
            return build_discussion_prompt(char, known_clues_text, revealed_text, other_chars_info, discussion_summary)
        elif phase == "voting":
            return build_voting_prompt(char, known_clues_text, revealed_text, other_chars_info, discussion_summary)
        else:
            return f"""你是{char.name}。
身份：{char.public_identity}
用中文回复。"""

    def get_known_clues(self) -> list[ClueData]:
        """获取已知的线索"""
        if not self.game_state:
            return []

        player_state = self.game_state.player_states.get(self.character_data.get("id"))
        if not player_state:
            return []

        return [
            self.archive.get_clue(cid)
            for cid in player_state.known_clues
            if self.archive and self.archive.get_clue(cid)
        ]

    def _clean_response(self, content: str | list) -> str:
        """清理回复内容，去除重复的speaker前缀和多余格式"""
        # 如果是列表，尝试提取文本内容
        if isinstance(content, list):
            if content and isinstance(content[0], dict):
                content = content[0].get("text", str(content[0]))
            else:
                content = str(content[0]) if content else ""

        # 确保是字符串
        content = str(content) if content else ""

        # 去除每行开头的 speaker 前缀
        name = self.name
        lines = content.split('\n')
        cleaned_lines = []
        for line in lines:
            # 使用字符类 [：:] 匹配全角冒号或半角冒号
            pattern = rf"^{re.escape(name)}[：:]\s*"
            cleaned_line = re.sub(pattern, "", line)
            cleaned_lines.append(cleaned_line)

        # 重新组合并去除首尾空白
        content = '\n'.join(cleaned_lines).strip()

        return content

    async def introduction(self) -> str:
        """自我介绍阶段"""
        self._sys_prompt = self._build_prompt(self.character_data, "introduction")
        msg = Msg("system", "请进行自我介绍，只说公开身份。", role="system")
        response = await self(msg)
        return self._clean_response(response.content)

    async def investigate(self, known_clues: list[ClueData] = None) -> str:
        """搜证阶段"""
        self._sys_prompt = self._build_prompt(self.character_data, "investigation", known_clues)
        msg = Msg("system", "请回应关于线索的询问。", role="system")
        response = await self(msg)
        return self._clean_response(response.content)

    async def discuss(self, known_clues: list[ClueData] = None) -> str:
        """讨论阶段"""
        self._sys_prompt = self._build_prompt(self.character_data, "discussion", known_clues)
        msg = Msg("system", "请发表你对案件的观点和推理。", role="system")
        response = await self(msg)
        return self._clean_response(response.content)

    async def vote(self, known_clues: list[ClueData] = None) -> tuple[str, str]:
        """投票阶段 - 返回 (vote_id, reasoning)"""
        self._sys_prompt = self._build_prompt(self.character_data, "voting", known_clues)
        msg = Msg("system", "请投票指认凶手，只回复凶手ID。", role="system")

        vote_model = get_vote_model([c.name for c in (self.archive.characters if self.archive else [])])
        response = await self(msg, structured_model=vote_model)

        vote_id = response.metadata.get("vote", "")
        reasoning = response.metadata.get("reasoning", "")
        return vote_id, reasoning


class DetectiveAgent(ReActAgent):
    """侦探角色 Agent（可选特殊角色）"""

    def __init__(self, name: str, model: DashScopeChatModel, **kwargs):
        sys_prompt = f"""你是{name}，一个神秘的侦探。

你有敏锐的观察力和推理能力，可以分析线索之间的关联。
你的任务是通过分析证据找出真凶。

特点：
- 善于发现细节和线索之间的联系
- 说话简洁有力，直击要害
- 经常提出关键性问题

用中文回复，推理过程要严谨。"""

        super().__init__(
            name=name,
            sys_prompt=sys_prompt,
            model=model,
            memory=InMemoryMemory(),
            formatter=DashScopeMultiAgentFormatter(),
            **kwargs
        )
