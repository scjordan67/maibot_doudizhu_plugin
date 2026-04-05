"""
全局会话管理器
==============

使用模块级单例保存所有活动的 ``GameSession``：

* ``games_by_group``：``group_stream_id -> GameSession``
* ``user_group``：``user_id -> group_stream_id``（快速查某用户所在桌）
* ``private_streams``：``user_id -> stream_id``（私聊推送手牌）

麦麦是多 chat_stream 并行的 bot，因此我们必须以 stream_id 为主键。
"""

from __future__ import annotations

from typing import Dict, Optional

from .game import GameSession


class SessionManager:
    def __init__(self):
        self.games_by_group: Dict[str, GameSession] = {}
        self.user_group: Dict[str, str] = {}
        self.private_streams: Dict[str, str] = {}

    # ----------- game lifecycle -----------
    def create_game(self, group_stream_id: str, basic_bet: int = 200) -> Optional[GameSession]:
        if group_stream_id in self.games_by_group:
            return None
        g = GameSession(group_stream_id=group_stream_id, basic_bet=basic_bet)
        self.games_by_group[group_stream_id] = g
        return g

    def get_game(self, group_stream_id: str) -> Optional[GameSession]:
        return self.games_by_group.get(group_stream_id)

    def end_game(self, group_stream_id: str) -> None:
        game = self.games_by_group.pop(group_stream_id, None)
        if not game:
            return
        for p in game.players:
            self.user_group.pop(p.user_id, None)

    def game_of_user(self, user_id: str) -> Optional[GameSession]:
        gsid = self.user_group.get(user_id)
        if gsid:
            return self.games_by_group.get(gsid)
        return None

    # ----------- user <-> game index -----------
    def bind_user(self, user_id: str, group_stream_id: str) -> None:
        self.user_group[user_id] = group_stream_id

    def unbind_user(self, user_id: str) -> None:
        self.user_group.pop(user_id, None)

    # ----------- private stream cache -----------
    def set_private_stream(self, user_id: str, stream_id: str) -> None:
        self.private_streams[user_id] = stream_id

    def get_private_stream(self, user_id: str) -> Optional[str]:
        return self.private_streams.get(user_id)


# 单例
manager = SessionManager()
