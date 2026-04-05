"""
斗地主牌型（Combination）
=========================

完整实现斗地主的全部牌型并支持比较大小与合法性检测。
参考 kono-dada/doudizhu Kotlin 版 Combination.kt 与 _Combination.kt。

公共入口：``find_combination(card_set)`` -> Combination。
比较：``a > b``、``a.same_type(b)``。
"""

from __future__ import annotations

from typing import List, Optional

from .card import Card, CardSet


# ----------------------------------------------------------------------
# 基类
# ----------------------------------------------------------------------
class Combination:
    """所有牌型的基类。"""

    name = "未知"

    def __init__(self, comparable: Card):
        self.comparable = comparable

    def same_type(self, other: "Combination") -> bool:
        if isinstance(self, Bomb) and isinstance(other, Bomb):
            return True
        return type(self) is type(other)

    def __gt__(self, other: "Combination") -> bool:
        return self.comparable.val > other.comparable.val

    def __lt__(self, other: "Combination") -> bool:
        return self.comparable.val < other.comparable.val

    def __eq__(self, other):  # noqa: D401
        return type(self) is type(other) and self.comparable == other.comparable

    def __repr__(self):
        return f"<{self.name}:{self.comparable.label}>"


class NotACombination(Combination):
    name = "非法牌型"

    def __init__(self):
        super().__init__(Card.NOT_A_CARD)


NOT_A_COMBINATION = NotACombination()


# ----------------------------------------------------------------------
# 具体牌型
# ----------------------------------------------------------------------
class Single(Combination):
    name = "单牌"


class Pair(Combination):
    name = "对子"


class Triple(Combination):
    name = "三张"


class Bomb(Combination):
    """炸弹基类（包含王炸）。"""


class OrdinaryBomb(Bomb):
    name = "炸弹"


class JokerBomb(Bomb):
    name = "王炸"

    def __init__(self):
        super().__init__(Card.COLORFUL_JOKER)

    def __gt__(self, other):  # 王炸压一切
        return not isinstance(other, JokerBomb)


class TripleWithSingle(Combination):
    name = "三带一"


class TripleWithPair(Combination):
    name = "三带一对"


class QuadWithTwoSingles(Combination):
    name = "四带二"


class QuadWithTwoPairs(Combination):
    name = "四带两对"


class Straight(Combination):
    """单顺（顺子）。"""
    name = "顺子"

    def __init__(self, start: Card, length: int):
        super().__init__(start)
        self.length = length

    def same_type(self, other):
        return isinstance(other, Straight) and other.length == self.length


class PairStraight(Combination):
    """连对。"""
    name = "连对"

    def __init__(self, start: Card, length: int):
        super().__init__(start)
        self.length = length  # 对子个数

    def same_type(self, other):
        return isinstance(other, PairStraight) and other.length == self.length


class TripleStraight(Combination):
    """飞机不带翼（三顺）。"""
    name = "飞机"

    def __init__(self, start: Card, length: int):
        super().__init__(start)
        self.length = length

    def same_type(self, other):
        return isinstance(other, TripleStraight) and other.length == self.length


class PlaneWithSingles(Combination):
    """飞机带单翼。"""
    name = "飞机带翼"

    def __init__(self, start: Card, length: int):
        super().__init__(start)
        self.length = length

    def same_type(self, other):
        return isinstance(other, PlaneWithSingles) and other.length == self.length


class PlaneWithPairs(Combination):
    """飞机带对翼。"""
    name = "飞机带对"

    def __init__(self, start: Card, length: int):
        super().__init__(start)
        self.length = length

    def same_type(self, other):
        return isinstance(other, PlaneWithPairs) and other.length == self.length


# ----------------------------------------------------------------------
# 识别函数：返回 Combination 或 None
# ----------------------------------------------------------------------
def _counts(cs: CardSet) -> dict:
    d: dict = {}
    for c in cs:
        d[c] = d.get(c, 0) + 1
    return d


def _is_single(cs: CardSet):
    return Single(cs[0]) if len(cs) == 1 else None


def _is_pair(cs: CardSet):
    if len(cs) == 2 and cs[0] == cs[1] and cs[0] not in (Card.GREY_JOKER, Card.COLORFUL_JOKER):
        return Pair(cs[0])
    return None


def _is_triple(cs: CardSet):
    if len(cs) == 3 and cs[0] == cs[1] == cs[2]:
        return Triple(cs[0])
    return None


def _is_bomb(cs: CardSet):
    if len(cs) == 4 and cs[0] == cs[1] == cs[2] == cs[3]:
        return OrdinaryBomb(cs[0])
    return None


def _is_joker_bomb(cs: CardSet):
    if len(cs) == 2 and Card.GREY_JOKER in cs and Card.COLORFUL_JOKER in cs:
        return JokerBomb()
    return None


def _is_triple_with_single(cs: CardSet):
    if len(cs) != 4:
        return None
    cnt = _counts(cs)
    if sorted(cnt.values()) == [1, 3]:
        triple_card = next(k for k, v in cnt.items() if v == 3)
        return TripleWithSingle(triple_card)
    return None


def _is_triple_with_pair(cs: CardSet):
    if len(cs) != 5:
        return None
    cnt = _counts(cs)
    if sorted(cnt.values()) == [2, 3]:
        triple_card = next(k for k, v in cnt.items() if v == 3)
        pair_card = next(k for k, v in cnt.items() if v == 2)
        # 不能是王凑对
        if pair_card in (Card.GREY_JOKER, Card.COLORFUL_JOKER):
            return None
        return TripleWithPair(triple_card)
    return None


def _is_quad_with_two_singles(cs: CardSet):
    if len(cs) != 6:
        return None
    cnt = _counts(cs)
    vals = sorted(cnt.values())
    # 4 + 1 + 1  或  4 + 2（但 2 必须是两张单张而不是对子？斗地主常见：4+2任意）
    if 4 in cnt.values():
        four_card = next(k for k, v in cnt.items() if v == 4)
        return QuadWithTwoSingles(four_card)
    return None


def _is_quad_with_two_pairs(cs: CardSet):
    if len(cs) != 8:
        return None
    cnt = _counts(cs)
    vals = sorted(cnt.values())
    if vals == [2, 2, 4]:
        four_card = next(k for k, v in cnt.items() if v == 4)
        # 对子不能含王
        for k, v in cnt.items():
            if v == 2 and k in (Card.GREY_JOKER, Card.COLORFUL_JOKER):
                return None
        return QuadWithTwoPairs(four_card)
    return None


def _is_straight(cs: CardSet):
    if len(cs) < 5:
        return None
    srt = CardSet(sorted(cs, key=lambda c: c.val))
    # 2 和王不能出现
    if srt[-1].val >= 13:
        return None
    for i in range(len(srt) - 1):
        if srt[i + 1].val - srt[i].val != 1:
            return None
    return Straight(srt[0], len(srt))


def _is_pair_straight(cs: CardSet):
    if len(cs) < 6 or len(cs) % 2 != 0:
        return None
    srt = CardSet(sorted(cs, key=lambda c: c.val))
    if srt[-1].val >= 13:
        return None
    for i in range(0, len(srt), 2):
        if srt[i] != srt[i + 1]:
            return None
    # 相邻对点数差1
    for i in range(0, len(srt) - 2, 2):
        if srt[i + 2].val - srt[i].val != 1:
            return None
    return PairStraight(srt[0], len(srt) // 2)


def _is_triple_straight(cs: CardSet):
    if len(cs) < 6 or len(cs) % 3 != 0:
        return None
    srt = CardSet(sorted(cs, key=lambda c: c.val))
    if srt[-1].val >= 13:
        return None
    for i in range(0, len(srt), 3):
        if srt[i] != srt[i + 1] or srt[i + 1] != srt[i + 2]:
            return None
    for i in range(0, len(srt) - 3, 3):
        if srt[i + 3].val - srt[i].val != 1:
            return None
    return TripleStraight(srt[0], len(srt) // 3)


def _is_plane_with_singles(cs: CardSet):
    # 长度 = 4k, k >= 2, 前 3k 为三顺，后 k 为任意单
    if len(cs) < 8 or len(cs) % 4 != 0:
        return None
    k = len(cs) // 4
    cnt = _counts(cs)
    # 三张牌点必须连续 k 个（且点数 < 2）
    triples = sorted([v for v, c in cnt.items() if c >= 3], key=lambda c: c.val)
    # 寻找 k 个连续三张
    best = _find_consecutive(triples, k)
    if not best:
        return None
    # 消去三张部分
    remain_counts = dict(cnt)
    for tc in best:
        remain_counts[tc] -= 3
        if remain_counts[tc] == 0:
            del remain_counts[tc]
    remain_total = sum(remain_counts.values())
    if remain_total != k:
        return None
    # 翼不能包含三张中的任何王炸对
    return PlaneWithSingles(best[0], k)


def _is_plane_with_pairs(cs: CardSet):
    if len(cs) < 10 or len(cs) % 5 != 0:
        return None
    k = len(cs) // 5
    cnt = _counts(cs)
    triples = sorted([v for v, c in cnt.items() if c >= 3], key=lambda c: c.val)
    best = _find_consecutive(triples, k)
    if not best:
        return None
    remain = dict(cnt)
    for tc in best:
        remain[tc] -= 3
        if remain[tc] == 0:
            del remain[tc]
    # 剩下必须是 k 个对子
    pairs = [v for v, c in remain.items() if c == 2]
    if len(pairs) != k or sum(remain.values()) != 2 * k:
        return None
    for k_card in remain:
        if k_card in (Card.GREY_JOKER, Card.COLORFUL_JOKER):
            return None
    return PlaneWithPairs(best[0], k)


def _find_consecutive(cards: List[Card], k: int) -> Optional[List[Card]]:
    """在有序列表中寻找 k 个连续点数（point<13 即不含 2、王）。"""
    valid = [c for c in cards if c.val < 13]
    for i in range(len(valid) - k + 1):
        ok = True
        for j in range(k - 1):
            if valid[i + j + 1].val - valid[i + j].val != 1:
                ok = False
                break
        if ok:
            return valid[i:i + k]
    return None


# ----------------------------------------------------------------------
# 总入口
# ----------------------------------------------------------------------
_IDENTIFIERS = [
    _is_joker_bomb,       # 先判王炸以免和"两张"冲突
    _is_single,
    _is_pair,
    _is_triple,
    _is_bomb,
    _is_triple_with_single,
    _is_triple_with_pair,
    _is_quad_with_two_singles,
    _is_quad_with_two_pairs,
    _is_straight,
    _is_pair_straight,
    _is_triple_straight,
    _is_plane_with_singles,
    _is_plane_with_pairs,
]


def find_combination(cards: CardSet) -> Combination:
    """返回符合的牌型；若无任何合法牌型返回 ``NOT_A_COMBINATION``。"""
    if len(cards) == 0:
        return NOT_A_COMBINATION
    # 先排序副本，避免污染调用方
    srt = CardSet(sorted(cards, key=lambda c: c.val))
    for fn in _IDENTIFIERS:
        try:
            res = fn(srt)
        except Exception:
            res = None
        if res is not None:
            return res
    return NOT_A_COMBINATION


def can_beat(new: Combination, last: Combination) -> bool:
    """``new`` 是否可以压过 ``last``（last 为 ``NOT_A_COMBINATION`` 代表自由出牌）。"""
    if isinstance(new, NotACombination):
        return False
    if isinstance(last, NotACombination):
        return True
    # 王炸通吃
    if isinstance(new, JokerBomb):
        return True
    # 普通炸弹压非炸
    if isinstance(new, OrdinaryBomb) and not isinstance(last, Bomb):
        return True
    # 同类型且点数更大
    if new.same_type(last) and new > last:
        return True
    return False
