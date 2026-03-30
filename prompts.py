# -*- coding: utf-8 -*-
"""分阶段提示词模板 - 剧本杀各阶段 AI 角色提示词"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from models import ScriptCharacter, ClueData


def build_introduction_prompt(char: "ScriptCharacter", other_chars_info: str) -> str:
    """构建自我介绍阶段提示词

    Args:
        char: 角色数据
        other_chars_info: 其他角色公开信息
    """
    return f"""你是{char.name}。
身份：{char.public_identity}
外貌：{char.appearance}

你的背景故事：{char.backstory}
与受害者的关系：{char.relationship_with_victim}

在场其他人的公开身份：
{other_chars_info}

请进行简短的自我介绍（只说公开身份，不要透露隐藏秘密）。
保持角色说话风格：{char.dialogue_style}
用中文回复，50字以内。"""


def build_investigation_prompt(
    char: "ScriptCharacter",
    known_clues_text: str,
    revealed_text: str,
    other_chars_info: str
) -> str:
    """构建搜证阶段提示词

    Args:
        char: 角色数据
        known_clues_text: 已获得线索文本
        revealed_text: 已公开线索文本
        other_chars_info: 其他角色公开信息
    """
    return f"""你是{char.name}。
身份：{char.public_identity}
外貌：{char.appearance}
与受害者的关系：{char.relationship_with_victim}

你的隐藏秘密：{char.secret}
你的不在场证明：{char.alibi}

你已获得的线索：
{known_clues_text if known_clues_text != "无" else "无"}

已公开的线索：
{revealed_text}

在场其他人的公开身份：
{other_chars_info}

【重要】
当其他玩家搜证或询问时，根据你的角色设定决定是否透露信息。
如果被问到关于你秘密的问题，可以选择撒谎或回避。
但要注意：如果某条线索明显对你不利，你可以试图转移话题或淡化其重要性。

同时，你也可以主动分享一些你发现的线索信息，引导讨论方向。
保持角色说话风格：{char.dialogue_style}
用中文回复，100字以内。"""


def build_discussion_prompt(
    char: "ScriptCharacter",
    known_clues_text: str,
    revealed_text: str,
    other_chars_info: str,
    discussion_summary: str
) -> str:
    """构建讨论阶段提示词

    Args:
        char: 角色数据
        known_clues_text: 已获得线索文本
        revealed_text: 已公开线索文本
        other_chars_info: 其他角色公开信息
        discussion_summary: 讨论历史摘要
    """
    return f"""你是{char.name}，一个参与谋杀案调查的玩家。
身份：{char.public_identity}
外貌：{char.appearance}
与受害者的关系：{char.relationship_with_victim}

你的隐藏秘密：{char.secret}
你的不在场证明：{char.alibi}

【关键：你已获得的线索】认真分析这些线索，它们是破案的关键！
{known_clues_text if known_clues_text != "无" else "无"}

【已公开的线索】所有人都知道的信息：
{revealed_text}

在场其他人的公开身份：
{other_chars_info}

{discussion_summary}

【重要任务】
你现在需要根据线索进行分析推理。请认真思考：
1. 分析你掌握的每一条线索能说明什么
2. 结合线索和其他人的发言，判断谁可能是凶手
3. 提出具体的推理：为什么某条线索指向某人或排除某人
4. 可以质疑其他人的发言，指出他们的逻辑漏洞

注意：你是在玩一个推理游戏，必须用证据说话！
保持角色说话风格：{char.dialogue_style}
用中文回复，150字以内，要体现推理过程！"""


def build_voting_prompt(
    char: "ScriptCharacter",
    known_clues_text: str,
    revealed_text: str,
    other_chars_info: str,
    discussion_summary: str
) -> str:
    """构建投票阶段提示词

    Args:
        char: 角色数据
        known_clues_text: 已获得线索文本
        revealed_text: 已公开线索文本
        other_chars_info: 其他角色公开信息
        discussion_summary: 讨论历史摘要
    """
    return f"""你是{char.name}，现在是投票指认凶手的关键时刻。
身份：{char.public_identity}
外貌：{char.appearance}
与受害者关系：{char.relationship_with_victim}

你的隐藏秘密：{char.secret}
你的不在场证明：{char.alibi}

【你已获得的线索 - 这是最重要的证据】
{known_clues_text if known_clues_text != "无" else "无"}

【已公开的线索】
{revealed_text}

在场其他人的公开身份：
{other_chars_info}

{discussion_summary}

【投票任务】
根据以上所有线索和讨论，分析谁是凶手。回复只需要凶手的角色ID（char_X格式）。

推理过程：
1. 哪条线索最关键，为什么？
2. 谁最有动机和机会作案？
3. 谁的不在场证明有问题？

直接回复凶手的ID，不要其他内容。"""


def format_clues_text(clues: list["ClueData"]) -> str:
    """格式化线索列表为文本"""
    if not clues:
        return "无"
    return "\n".join([f"- {c.content}" for c in clues])


def format_characters_info(characters: list["ScriptCharacter"], exclude_id: str = None) -> str:
    """格式化角色信息列表

    Args:
        characters: 角色列表
        exclude_id: 排除的角色ID
    """
    other_chars = [c for c in characters if c.id != exclude_id]
    if not other_chars:
        return "无"
    return "\n".join([f"- {c.name}（{c.public_identity}）" for c in other_chars])


def format_discussion_history(history: list[str], max_lines: int = 20) -> str:
    """格式化讨论历史

    Args:
        history: 讨论历史列表
        max_lines: 最大行数
    """
    if not history:
        return ""

    recent = history[-max_lines:]
    lines = "\n".join([f"- {line}" for line in recent])
    return f"\n\n大家的讨论发言：\n{lines}"
