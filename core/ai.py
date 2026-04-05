"""
AI 玩家 / 托管策略
==================

本模块只做 **启发式托管**，不调用 LLM 以避免出牌延迟。
LLM 用于发牌人的“解说”文本（见 ``narrator.py``）。

托管原则（简化版）：

* 若轮到自己可自由出牌：出手中最小的单张。
* 若要压上家：尝试找同牌型中刚好能压过的最小组合；
  找不到就走“要不起”（pass），除非可以用炸弹/王炸。
* 最后一张必胜情况下出完。
"""

from __future__ import annotations

from typing import List, Optional

from .card import Card, CardSet
from .combination import (
    Bomb,
    Combination,
    JokerBomb,
    NotACombination,
    OrdinaryBomb,
    Pair,
    Single,
    Triple,
    find_combination,
)


def auto_play(hand: CardSet, last: Combination) -> Optional[CardSet]:
    """返回一组要出的牌；None 表示“不出”。"""
    hand_sorted = CardSet(sorted(hand, key=lambda c: c.val))

    # 自由出牌：打最小的单张
    if isinstance(last, NotACombination):
        return CardSet([hand_sorted[0]])

    # 找同类型小牌压上家
    cand = _find_beat(hand_sorted, last)
    if cand:
        return cand

    # 尝试炸弹 / 王炸（当上家不是炸弹时）
    if not isinstance(last, Bomb):
        bomb = _find_bomb(hand_sorted)
        if bomb:
            return bomb
    # 王炸兜底
    if (Card.GREY_JOKER in hand_sorted and
            Card.COLORFUL_JOKER in hand_sorted and
            not isinstance(last, JokerBomb)):
        return CardSet([Card.GREY_JOKER, Card.COLORFUL_JOKER])
    return None


def _find_bomb(hand: CardSet) -> Optional[CardSet]:
    counts: dict = {}
    for c in hand:
        counts[c] = counts.get(c, 0) + 1
    for c, n in counts.items():
        if n >= 4:
            return CardSet([c, c, c, c])
    return None


def _find_beat(hand: CardSet, last: Combination) -> Optional[CardSet]:
    """对常见牌型寻找能压过的最小组合。其它牌型退回 None（托管直接 pass）。"""
    # 单牌
    if isinstance(last, Single):
        for c in hand:
            if c.val > last.comparable.val:
                return CardSet([c])
        return None
    # 对子
    if isinstance(last, Pair):
        counts: dict = {}
        for c in hand:
            counts[c] = counts.get(c, 0) + 1
        pairs = sorted([k for k, v in counts.items() if v >= 2], key=lambda c: c.val)
        for c in pairs:
            if c.val > last.comparable.val:
                return CardSet([c, c])
        return None
    # 三张（无带）
    if isinstance(last, Triple):
        counts: dict = {}
        for c in hand:
            counts[c] = counts.get(c, 0) + 1
        triples = sorted([k for k, v in counts.items() if v >= 3], key=lambda c: c.val)
        for c in triples:
            if c.val > last.comparable.val:
                return CardSet([c, c, c])
        return None
    # 其它复杂牌型：暴力尝试——尝试所有子集做 find_combination 太贵，直接 pass
    return None
