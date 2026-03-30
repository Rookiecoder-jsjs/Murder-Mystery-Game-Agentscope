# -*- coding: utf-8 -*-
"""剧本杀多 Agent 协作管理"""

import asyncio
from typing import Optional, Any
from dataclasses import dataclass, field

from agentscope.message import Msg

from models import StoryArchive, GameState, ClueData, PlayerState
from game_agent import ScriptCharacterAgent, get_vote_model
from user_agent import UserAgent


@dataclass
class PhaseResult:
    """阶段执行结果"""
    phase: str
    messages: list[dict] = field(default_factory=list)
    votes: dict = field(default_factory=dict)
    game_ended: bool = False
    winner: Optional[str] = None
    error: Optional[str] = None


class ScriptKillHub:
    """剧本杀多 Agent 协作管理"""

    phases = ["introduction", "investigation", "discussion", "voting", "reveal"]

    def __init__(
        self,
        characters: list[ScriptCharacterAgent],
        user_agent: UserAgent,
        archive: StoryArchive,
        game_state: GameState = None
    ):
        self.characters = characters
        self.user = user_agent
        self.archive = archive
        self.game_state = game_state or GameState(story_id=archive.id)
        self.all_agents = characters + [user_agent]

        self._current_phase_index = 0
        self._init_game_state()

    def _init_game_state(self):
        """初始化游戏状态"""
        if not self.game_state.player_states:
            for char in self.archive.characters:
                self.game_state.player_states[char.id] = PlayerState(
                    character_id=char.id
                )

        # 初始化场景公开线索 - holder_id == "scene" 的线索一开始就公开
        for clue in self.archive.clues:
            if clue.holder_id == "scene":
                clue.reveal_to_all = True

    @property
    def phase(self) -> str:
        """当前阶段 - 优先使用 game_state.phase"""
        # 如果 game_state.phase 被手动设置，使用它
        if self.game_state.phase and self.game_state.phase != self.phases[self._current_phase_index]:
            return self.game_state.phase
        return self.phases[self._current_phase_index]

    @phase.setter
    def phase(self, value: str):
        """设置阶段 - 同时更新 _current_phase_index"""
        if value in self.phases:
            self._current_phase_index = self.phases.index(value)
            self.game_state.phase = value
        else:
            self.game_state.phase = value

    def next_phase(self):
        """进入下一阶段"""
        if self._current_phase_index < len(self.phases) - 1:
            self._current_phase_index += 1
            self.game_state.phase = self.phases[self._current_phase_index]
            print(f"[阶段切换] 进入 {self.phase} 阶段")
        return self.phase

    def _get_character_agent(self, character_id: str) -> Optional[ScriptCharacterAgent]:
        """根据角色ID获取Agent"""
        for agent in self.characters:
            if agent.character_data.get("id") == character_id:
                return agent
        return None

    def _get_alive_agents(self) -> list:
        """获取存活的所有Agent"""
        alive = []
        for agent in self.all_agents:
            char_id = agent.character_data.get("id") if hasattr(agent, 'character_data') else None
            if char_id:
                state = self.game_state.player_states.get(char_id)
                if state and state.is_alive:
                    alive.append(agent)
            else:
                alive.append(agent)
        return alive

    async def introduction_phase(self) -> PhaseResult:
        """自我介绍阶段"""
        print(f"\n{'='*60}")
        print("【自我介绍阶段】")
        print(f"{'='*60}\n")

        messages = []
        print(f"欢迎来到{self.archive.title}！现在开始自我介绍阶段。\n")

        for agent in self.all_agents:
            if isinstance(agent, UserAgent):
                response = await agent(Msg("system", "请进行自我介绍。", role="system"))
                print(f"\n【{agent.name}】{response.content}")
                messages.append({"speaker": agent.name, "message": response.content})
            else:
                response = await agent.introduction()
                print(f"\n【{agent.name}】{response}")
                messages.append({"speaker": agent.name, "message": response})

        return PhaseResult(phase=self.phase, messages=messages)

    async def investigation_phase(self) -> PhaseResult:
        """搜证阶段"""
        print(f"\n{'='*60}")
        print("【搜证阶段】")
        print(f"{'='*60}\n")

        messages = []
        print("现在是搜证阶段。每位玩家可以获得1条线索。\n")

        for agent in self.all_agents:
            char_id = agent.character_data.get("id") if hasattr(agent, 'character_data') else None
            distributed = []
            if char_id:
                distributed = self._distribute_random_clues(char_id, 1)

            if isinstance(agent, UserAgent):
                known_clues = self._get_known_clues(char_id) if char_id else []
                if distributed:
                    print(f"\n【{agent.name}】你获得了 {len(distributed)} 条线索:")
                    for clue in distributed:
                        print(f"  - [{clue.type}] {clue.content}")
                        if clue.holder_id != "scene":
                            holder = self._get_character_by_id(clue.holder_id)
                            holder_name = holder.name if holder else "未知"
                            print(f"    (持有者: {holder_name})")
                else:
                    print(f"\n【{agent.name}】暂无可获得的线索")
                messages.append({
                    "speaker": agent.name,
                    "message": f"获得了 {len(distributed)} 条线索",
                    "clues": [c.content for c in distributed]
                })
            else:
                known_clues = self._get_known_clues(char_id) if char_id else []
                response = await agent.investigate(known_clues)
                print(f"\n【{agent.name}】{response}")
                messages.append({"speaker": agent.name, "message": response})

        return PhaseResult(phase=self.phase, messages=messages)

    async def discussion_phase(self, rounds: int = 3) -> PhaseResult:
        """讨论阶段

        Args:
            rounds: 讨论轮数
        """
        print(f"\n{'='*60}")
        print("【讨论阶段】")
        print(f"{'='*60}\n")

        messages = []
        print(f"现在是讨论阶段。大家可以自由讨论{rounds}轮，分析线索，找出凶手。\n")

        for round_num in range(rounds):
            print(f"\n--- 第 {round_num + 1} 轮讨论 ---")

            for agent in self._get_alive_agents():
                char_id = agent.character_data.get("id") if hasattr(agent, 'character_data') else None
                known_clues = self._get_known_clues(char_id) if char_id else []

                if isinstance(agent, UserAgent):
                    print(f"\n请 {agent.name} 发言...")
                    response = await agent(Msg("system", "请发表你的观点。", role="system"))
                    print(f"【{agent.name}】{response.content}")
                    messages.append({
                        "round": round_num + 1,
                        "speaker": agent.name,
                        "message": response.content
                    })
                    self.game_state.discussion_history.append(f"{agent.name}: {response.content}")
                else:
                    response = await agent.discuss(known_clues)
                    print(f"【{agent.name}】{response}")
                    messages.append({
                        "round": round_num + 1,
                        "speaker": agent.name,
                        "message": response
                    })
                    self.game_state.discussion_history.append(f"{agent.name}: {response}")

        return PhaseResult(phase=self.phase, messages=messages)

    async def voting_phase(self) -> PhaseResult:
        """投票阶段"""
        print(f"\n{'='*60}")
        print("【投票阶段】")
        print(f"{'='*60}\n")

        votes = {}
        print("现在是投票阶段。请每位存活玩家投票指认凶手。\n")

        for agent in self._get_alive_agents():
            char_id = agent.character_data.get("id") if hasattr(agent, 'character_data') else None
            known_clues = self._get_known_clues(char_id) if char_id else []

            if isinstance(agent, UserAgent):
                print(f"\n请 {agent.name} 投票...")
                response = await agent(Msg("system", "请投票指认凶手。", role="system"))
                votes[agent.name] = response.content
                print(f"【{agent.name}】投票给: {response.content}")
            else:
                vote_id, reasoning = await agent.vote(known_clues)
                votes[agent.name] = vote_id
                print(f"【{agent.name}】投票给: {vote_id}")

        result = self._tally_votes(votes)
        return PhaseResult(phase=self.phase, votes=votes, **result)

    def _tally_votes(self, votes: dict) -> dict:
        """统计投票结果

        Returns:
            dict: 包含 game_ended, winner 的结果
        """
        import numpy as np

        vote_list = list(votes.values())
        if not vote_list:
            return {"game_ended": False, "winner": None}

        names, counts = np.unique(vote_list, return_counts=True)
        max_count = max(counts)
        winners = names[counts == max_count]

        total_alive = len(self._get_alive_agents())
        required_votes = (total_alive * 2) // 3 + 1

        if len(winners) > 1:
            return {"game_ended": False, "winner": None, "error": "投票平局"}

        winner_id = winners[0]
        votes_for_winner = max_count

        if votes_for_winner >= required_votes:
            if winner_id == self.archive.case.true_killer:
                self.game_state.game_ended = True
                self.game_state.winner = "good"
                return {
                    "game_ended": True,
                    "winner": "good",
                    "message": f"凶手{winner_id}被投票出局！好人胜利！"
                }
            else:
                self.game_state.game_ended = True
                self.game_state.winner = "killer"
                char = self._get_character_by_id(winner_id)
                return {
                    "game_ended": True,
                    "winner": "killer",
                    "message": f"{char.name if char else winner_id}被投票出局！但这不是凶手，凶手逃脱！"
                }
        else:
            return {
                "game_ended": False,
                "winner": None,
                "error": f"票数不足，需要{required_votes}票，实际{votes_for_winner}票"
            }

    def _get_character_by_id(self, char_id: str):
        """根据ID获取角色"""
        for char in self.archive.characters:
            if char.id == char_id:
                return char
        return None

    def get_character_id_by_name(self, name: str) -> Optional[str]:
        """通过名字查找角色ID"""
        for char in self.archive.characters:
            if char.name == name:
                return char.id
        return None

    def can_accuse(self, player_id: str) -> bool:
        """检查玩家是否可以指认"""
        state = self.game_state.player_states.get(player_id)
        if not state:
            return False
        return state.is_alive and state.accusation_points >= 1 and not state.has_accused

    def accuse(self, player_id: str, target_id: str) -> tuple[bool, str, bool]:
        """玩家指认嫌疑人

        Returns:
            (是否正确, 消息, 游戏是否结束)
        """
        state = self.game_state.player_states.get(player_id)
        if not state:
            return False, "玩家不存在", False

        if not state.is_alive:
            return False, "玩家已淘汰", False

        if state.accusation_points < 1 or state.has_accused:
            return False, "没有指认次数", False

        target_char = self._get_character_by_id(target_id)
        target_name = target_char.name if target_char else target_id

        # 执行指认
        state.accusation_points -= 1
        state.has_accused = True
        self.phase = "reveal"

        if target_id == self.archive.case.true_killer:
            # 正确指认凶手
            self.game_state.game_ended = True
            self.game_state.winner = "good"
            return True, f"你指认了 {target_name}，正确！凶手被抓！好人胜利！", True
        else:
            # 错误指认
            killer = self._get_character_by_id(self.archive.case.true_killer)
            killer_name = killer.name if killer else self.archive.case.true_killer
            self.game_state.game_ended = True
            self.game_state.winner = "killer"
            return False, f"你指认了 {target_name}，错误！真凶是 {killer_name}！凶手逃脱！", True

    def submit_vote(self, player_id: str, target_id: str) -> bool:
        """玩家投票"""
        state = self.game_state.player_states.get(player_id)
        if not state or not state.is_alive:
            return False

        if self.game_state.phase != "voting":
            return False

        state.vote = target_id
        self.game_state.votes_record.append({
            "player_id": player_id,
            "target_id": target_id
        })
        return True

    def check_voting_result(self) -> tuple[Optional[str], str, bool, bool, Optional[str]]:
        """检查投票结果

        Returns:
            (获胜者ID, 条件描述, 是否平票, 游戏是否结束, 胜利方)
        """
        import numpy as np

        votes = {}
        for record in self.game_state.votes_record:
            player_id = record["player_id"]
            target_id = record["target_id"]
            agent = None
            for a in self.all_agents:
                cid = a.character_data.get("id") if hasattr(a, 'character_data') else None
                if cid == player_id:
                    agent = a
                    break
            if agent:
                votes[agent.name] = target_id

        if not votes:
            return None, "", False, False, None

        vote_list = list(votes.values())
        names, counts = np.unique(vote_list, return_counts=True)
        max_count = max(counts)
        winners = names[counts == max_count]

        total_alive = sum(
            1 for a in self.all_agents
            if a.character_data.get("id") and
            self.game_state.player_states.get(a.character_data.get("id")).is_alive
        )
        required_votes = (total_alive * 2) // 3 + 1

        # 构建投票结果描述
        vote_counts = {}
        for name, count in zip(names, counts):
            vote_counts[name] = count
        conditions = ", ".join([f"{name}: {count}票" for name, count in vote_counts.items()])

        if len(winners) > 1:
            # 平票
            return None, f"平票: {conditions}", True, False, None

        winner_id = winners[0]
        votes_for_winner = max_count

        if votes_for_winner >= required_votes:
            # 通过绝对多数
            # 淘汰被指控者
            winner_char = self._get_character_by_id(winner_id)
            if winner_char:
                winner_state = self.game_state.player_states.get(winner_id)
                if winner_state:
                    winner_state.is_alive = False
                    self.game_state.eliminated_id = winner_id

            if winner_id == self.archive.case.true_killer:
                # 凶手被淘汰 - 好人胜利
                return winner_id, conditions, False, True, "good"
            else:
                # 非凶手被淘汰 - 凶手胜利
                return winner_id, conditions, False, True, "killer"
        else:
            # 票数不足
            return None, conditions, False, False, None

    def _get_known_clues(self, character_id: str) -> list[ClueData]:
        """获取角色已知的线索"""
        state = self.game_state.player_states.get(character_id)
        if not state:
            return []
        return [
            self.archive.get_clue(cid)
            for cid in state.known_clues
            if cid and self.archive.get_clue(cid)
        ]

    def _distribute_random_clues(self, player_id: str, count: int = 1) -> list:
        """随机分配线索给玩家 - 从未分配的线索中随机选择（不含场景公开线索）"""
        import random

        state = self.game_state.player_states.get(player_id)
        if not state:
            return []

        # 线索分配记录：使用 archive 上的一个集合来追踪已分配的线索
        if not hasattr(self.archive, '_distributed_clue_ids'):
            self.archive._distributed_clue_ids = set()

        # 可分配的线索：未被任何玩家获得且不是场景公开的线索
        # 场景线索（holder_id == "scene"）一开始就公开，不需要分配
        available_clues = []
        for clue in self.archive.clues:
            if clue.holder_id == "scene":
                continue  # 跳过场景线索，它们已经公开
            if clue.id not in state.known_clues:
                if clue.id not in self.archive._distributed_clue_ids:
                    available_clues.append(clue)

        if not available_clues:
            return []

        selected = random.sample(available_clues, min(count, len(available_clues)))
        distributed = []
        for clue in selected:
            if clue.id not in state.known_clues:
                state.known_clues.append(clue.id)
                self.archive._distributed_clue_ids.add(clue.id)
                distributed.append(clue)

        if distributed:
            self.game_state.investigation_count += 1

        return distributed

    def reveal(self) -> dict:
        """真相揭晓"""
        print(f"\n{'='*60}")
        print("【真相揭晓】")
        print(f"{'='*60}\n")

        print(f"案件：{self.archive.title}")
        print(f"背景：{self.archive.case.background}")
        print(f"\n死者：{self.archive.case.victim}")
        print(f"死因：{self.archive.case.crime}")

        killer = self._get_character_by_id(self.archive.case.true_killer)
        print(f"\n真凶：{killer.name if killer else self.archive.case.true_killer}")

        print(f"\n{'='*60}")
        print("【真相】")
        print(f"{'='*60}\n")
        print(self.archive.story_content)

        return {
            "title": self.archive.title,
            "background": self.archive.case.background,
            "victim": self.archive.case.victim,
            "killer": killer.name if killer else "未知",
            "truth": self.archive.story_content,
            "winner": self.game_state.winner
        }
