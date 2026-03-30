# -*- coding: utf-8 -*-
"""User agent module - handles real user input or auto-generates for API mode."""
from typing import Any, Optional

from agentscope.message import Msg
from agentscope.agent import AgentBase


class UserAgent(AgentBase):
    """处理真实用户输入的 Agent（API 模式下自动生成回复）"""

    def __init__(self, name: str, role: str = "", character_id: str = "", auto_reply: bool = True):
        super().__init__()
        self.name = name
        self.role = role
        self.character_id = character_id
        self.auto_reply = auto_reply  # API 模式下自动生成回复

    @property
    def character_data(self) -> dict:
        """返回角色数据字典，用于兼容 ScriptCharacterAgent 的接口"""
        return {"id": self.character_id, "name": self.name}

    async def reply(self, msg: Msg | None = None, **kwargs: Any) -> Msg:
        """显示系统消息给用户，收集用户输入或自动生成回复

        注意：AgentBase.__call__ 会调用此方法
        """
        if self.auto_reply:
            return self._auto_reply(msg)

        if msg:
            print(f"\n{'=' * 60}")
            print(f"【{msg.name}】{msg.content}")
            print(f"{'=' * 60}\n")

        user_input = input("请输入你的回复: ")
        return Msg(self.name, user_input, role="assistant", metadata={})

    def _auto_reply(self, msg: Msg | None = None) -> Msg:
        """API 模式下自动生成回复"""
        if msg and "自我介绍" in str(msg.content):
            content = f"大家好，我是{self.name}，{self.role}。"
        elif msg and "搜证" in str(msg.content):
            content = "我正在搜证..."
        elif msg and "讨论" in str(msg.content):
            content = "我正在思考..."
        elif msg and "投票" in str(msg.content):
            content = "我选择投票..."
        else:
            content = f"我是{self.name}，{self.role}。"

        print(f"\n【{self.name}】{content}")
        return Msg(self.name, content, role="assistant", metadata={})

    async def __call__(self, msg: Msg | None = None, **kwargs: Any) -> Msg:
        """调用 agent，返回回复"""
        return await self.reply(msg, **kwargs)

    def observe(self, msg: Msg | list[Msg] | None) -> None:
        """观察消息"""
        pass
