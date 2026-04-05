"""
扑克牌基础类型 - 斗地主
=====================

定义单张牌 ``Card`` 与牌集合 ``CardSet``，
从 kono-dada/doudizhu 的 Kotlin 版本移植，概念与命名保持一致。

* 牌面 value 代表大小，3 最小(1)，彩色王 15 最大。
* 字符串 id 用来做输入解析，``10`` 特殊处理。
"""

from __future__ import annotations

from enum import Enum
from typing import Iterable, List


class Card(Enum):
    """斗地主中的一张牌。"""

    THREE = (1, "3")
    FOUR = (2, "4")
    FIVE = (3, "5")
    SIX = (4, "6")
    SEVEN = (5, "7")
    EIGHT = (6, "8")
    NINE = (7, "9")
    TEN = (8, "10")
    J = (9, "J")
    Q = (10, "Q")
    K = (11, "K")
    A = (12, "A")
    TWO = (13, "2")
    GREY_JOKER = (14, "小王")
    COLORFUL_JOKER = (15, "大王")
    # 乱出牌时占位
    NOT_A_CARD = (100, "?")

    def __init__(self, value: int, label: str):
        self._value_ = value
        self.label = label

    @property
    def val(self) -> int:
        return self._value_

    def __lt__(self, other: "Card") -> bool:
        return self.val < other.val

    def __le__(self, other: "Card") -> bool:
        return self.val <= other.val

    # --------------------------------------------------------------
    # 解析 & 工厂
    # --------------------------------------------------------------
    @classmethod
    def from_string(cls, s: str) -> "Card":
        s = s.strip().upper()
        if s in ("10", "T"):
            return cls.TEN
        alias = {
            "3": cls.THREE, "4": cls.FOUR, "5": cls.FIVE, "6": cls.SIX,
            "7": cls.SEVEN, "8": cls.EIGHT, "9": cls.NINE,
            "J": cls.J, "Q": cls.Q, "K": cls.K, "A": cls.A, "1": cls.A,
            "2": cls.TWO,
            "小王": cls.GREY_JOKER, "SJ": cls.GREY_JOKER, "W": cls.GREY_JOKER,
            "大王": cls.COLORFUL_JOKER, "BJ": cls.COLORFUL_JOKER,
            "鬼": cls.GREY_JOKER, "王": cls.COLORFUL_JOKER,
        }
        return alias.get(s, cls.NOT_A_CARD)

    @classmethod
    def from_value(cls, v: int) -> "Card":
        for c in cls:
            if c.val == v:
                return c
        return cls.NOT_A_CARD

    @classmethod
    def basic_deck(cls) -> "CardSet":
        """13 种普通牌（A 开头仅为保持原作顺序，后续会重排）"""
        return CardSet([
            cls.A, cls.TWO, cls.THREE, cls.FOUR, cls.FIVE, cls.SIX,
            cls.SEVEN, cls.EIGHT, cls.NINE, cls.TEN, cls.J, cls.Q, cls.K,
        ])

    @classmethod
    def jokers(cls) -> "CardSet":
        return CardSet([cls.GREY_JOKER, cls.COLORFUL_JOKER])


class CardSet(list):
    """牌的集合，支持：包含判断、按点数排序、美化字符串。

    继承 list 以便直接 ``+``、``len``、``for`` 循环。
    """

    def __init__(self, iterable: Iterable[Card] = ()):
        super().__init__(iterable)

    # ----- 核心工具 -----
    def have(self, other: "CardSet") -> bool:
        """判断 self 是否完全包含 other（考虑相同牌的数量）。"""
        copy = list(self)
        for c in other:
            try:
                copy.remove(c)
            except ValueError:
                return False
        return True

    def sort_by_value(self) -> "CardSet":
        self.sort(key=lambda c: c.val)
        return self

    def to_sorted_string(self) -> str:
        self.sort_by_value()
        return "".join(f"[{c.label}]" for c in self)

    def __str__(self) -> str:  # 非排序
        return "".join(f"[{c.label}]" for c in self)

    def __eq__(self, other) -> bool:
        if not isinstance(other, CardSet):
            return False
        return self.have(other) and other.have(self)

    def __hash__(self):  # 让 CardSet 可以进 set
        return hash(tuple(sorted(c.val for c in self)))

    # ----- 便捷构造 -----
    def copy(self) -> "CardSet":  # type: ignore[override]
        return CardSet(list(self))

    def remove_all(self, other: "CardSet") -> None:
        for c in other:
            self.remove(c)


class HandCards(CardSet):
    """玩家手牌。"""

    def play(self, cards: "CardSet") -> None:
        self.remove_all(cards)


def deserialize_cards(raw: str) -> CardSet:
    """
    把玩家输入的字符串转成 ``CardSet``。

    支持::

        "3456789" -> 顺子
        "333"     -> 三张
        "10JQKA"  -> 顺子(含10)
        "大王小王" / "王鬼" -> 王炸
        "3 3 3 3" -> 炸弹(空格忽略)
    """
    text = raw.strip().replace(" ", "").replace(",", "").replace("，", "")
    cards = CardSet()

    # 1. 先抽取 "10"
    while True:
        idx = text.find("10")
        if idx == -1:
            break
        cards.append(Card.TEN)
        text = text[:idx] + text[idx + 2:]

    # 2. 双字符别名：大王/小王
    for alias, card in (
        ("大王", Card.COLORFUL_JOKER),
        ("小王", Card.GREY_JOKER),
    ):
        while alias in text:
            cards.append(card)
            text = text.replace(alias, "", 1)

    # 3. 剩余单字符
    for ch in text:
        card = Card.from_string(ch)
        cards.append(card)
    return cards
