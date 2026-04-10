"""doudizhu_plugin.core —— 斗地主核心逻辑（纯 Python，无框架耦合）。"""

from .card import Card, CardSet, HandCards, deserialize_cards
from .combination import (
    Bomb,
    Combination,
    JokerBomb,
    NotACombination,
    NOT_A_COMBINATION,
    OrdinaryBomb,
    Pair,
    Single,
    Straight,
    Triple,
    can_beat,
    find_combination,
)
from .game import GameSession, Phase, Player
from .session_manager import manager
from .beans import beans_mgr, BeansManager, INITIAL_BEANS, SUBSIDY_THRESHOLD

__all__ = [
    "Card", "CardSet", "HandCards", "deserialize_cards",
    "Combination", "NotACombination", "NOT_A_COMBINATION",
    "Single", "Pair", "Triple", "Straight",
    "Bomb", "OrdinaryBomb", "JokerBomb",
    "find_combination", "can_beat",
    "GameSession", "Phase", "Player",
    "manager",
    "beans_mgr", "BeansManager", "INITIAL_BEANS", "SUBSIDY_THRESHOLD",
]
