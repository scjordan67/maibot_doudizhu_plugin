"""
斗地主游戏状态机
================

一个 ``GameSession`` 代表一张 "牌桌"（一个群一个游戏）。
相对 mirai 原版做了重要调整：

* 无事件订阅循环，所有交互都由 ``Command`` 组件 push 事件到本对象；
* AI 只做 **发牌人 / 裁判**，不是玩家，也不代打；
* 结算数据通过 ``settle_summary()`` 交给上层，欢乐豆逻辑在 Command 层处理。
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional

from .card import Card, CardSet, HandCards
from .combination import Bomb, Combination, NotACombination, can_beat, find_combination


class Phase(str, Enum):
    PREPARE = "prepare"   # 等待 3 人入桌
    BID = "bid"           # 叫地主
    PLAY = "play"         # 出牌
    FINISHED = "finished"


@dataclass
class Player:
    user_id: str
    nickname: str
    stream_id: Optional[str] = None  # 私聊 stream，用来私发手牌
    hand: HandCards = field(default_factory=HandCards)
    is_landlord: bool = False

    def __str__(self):
        return self.nickname or self.user_id


@dataclass
class GameSession:
    group_stream_id: str              # 游戏所在群的 stream_id
    basic_bet: int = 200
    players: List[Player] = field(default_factory=list)
    phase: Phase = Phase.PREPARE
    di_zhu_pai: CardSet = field(default_factory=CardSet)
    landlord_index: int = -1          # players 中的下标
    current_index: int = 0            # 轮到谁出牌 / 叫地主
    last_comb: Combination = field(default_factory=NotACombination)
    last_cards: CardSet = field(default_factory=CardSet)
    last_player_index: int = -1        # 最近一次成功出牌的玩家
    magnification: int = 1             # 倍数（炸弹翻倍）
    bid_round_start: int = 0           # 叫地主起始位
    bid_pass_count: int = 0
    created_at: float = field(default_factory=time.time)
    # 已同意叫地主的人，最后得分最高者当地主（此处简化：第一个叫的即为地主）
    winner_id: Optional[str] = None

    # ------------------------------------------------------------------
    # 入桌 / 退桌
    # ------------------------------------------------------------------
    def is_full(self) -> bool:
        return len(self.players) >= 3

    def find_player(self, user_id: str) -> Optional[Player]:
        for p in self.players:
            if p.user_id == user_id:
                return p
        return None

    def add_player(self, user_id: str, nickname: str) -> bool:
        if self.is_full() or self.find_player(user_id):
            return False
        self.players.append(Player(user_id=user_id, nickname=nickname))
        return True

    def remove_player(self, user_id: str) -> bool:
        p = self.find_player(user_id)
        if p and self.phase == Phase.PREPARE:
            self.players.remove(p)
            return True
        return False

    # ------------------------------------------------------------------
    # 发牌
    # ------------------------------------------------------------------
    def deal(self):
        deck: List[Card] = []
        # 普通 52 张（4 花色用重复代替）
        for _ in range(4):
            for c in Card.basic_deck():
                deck.append(c)
        deck.append(Card.GREY_JOKER)
        deck.append(Card.COLORFUL_JOKER)
        random.shuffle(deck)
        self.di_zhu_pai = CardSet(deck[51:54])
        for i in range(3):
            self.players[i].hand = HandCards(deck[i * 17:(i + 1) * 17])
            self.players[i].hand.sort_by_value()

    # ------------------------------------------------------------------
    # 叫地主阶段
    # ------------------------------------------------------------------
    def start_bid(self):
        self.phase = Phase.BID
        self.bid_round_start = random.randint(0, 2)
        self.current_index = self.bid_round_start
        self.bid_pass_count = 0

    def bid(self, user_id: str, want: bool) -> tuple[bool, str]:
        """返回 (是否推进, 描述文本)"""
        if self.phase != Phase.BID:
            return False, "现在不是叫地主阶段"
        cur = self.players[self.current_index]
        if cur.user_id != user_id:
            return False, f"现在轮到 {cur.nickname} 叫地主"
        if want:
            cur.is_landlord = True
            self.landlord_index = self.current_index
            cur.hand.extend(self.di_zhu_pai)
            cur.hand.sort_by_value()
            self.phase = Phase.PLAY
            self.current_index = self.landlord_index
            self.last_player_index = self.landlord_index
            return True, f"{cur.nickname} 当上了地主！底牌：{self.di_zhu_pai}"
        else:
            self.bid_pass_count += 1
            self.current_index = (self.current_index + 1) % 3
            if self.bid_pass_count >= 3:
                # 三人全不叫，重开
                for p in self.players:
                    p.is_landlord = False
                self.deal()
                self.start_bid()
                return True, "三位玩家都不叫地主，重新发牌～"
            return True, f"{cur.nickname} 不叫。下一位：{self.players[self.current_index].nickname}"

    # ------------------------------------------------------------------
    # 出牌阶段
    # ------------------------------------------------------------------
    def play_cards(self, user_id: str, cards: CardSet) -> tuple[bool, str, Optional[Combination]]:
        """出牌。返回 (是否成功, 描述, 本次牌型)。"""
        if self.phase != Phase.PLAY:
            return False, "现在不是出牌阶段", None
        cur = self.players[self.current_index]
        if cur.user_id != user_id:
            return False, f"还没轮到你哦，现在是 {cur.nickname}", None
        if not cur.hand.have(cards):
            return False, "你的手牌里没有这些牌呢", None
        comb = find_combination(cards)
        if isinstance(comb, NotACombination):
            return False, "这不是合法的牌型", None
        # 自己的回合可以自由出；否则必须压过上家
        is_free = (self.current_index == self.last_player_index) or \
                  isinstance(self.last_comb, NotACombination)
        if not is_free and not can_beat(comb, self.last_comb):
            return False, "这张牌压不过上家", None
        # 成功
        cur.hand.play(cards)
        self.last_comb = comb
        self.last_cards = CardSet(sorted(cards, key=lambda c: c.val))
        self.last_player_index = self.current_index
        if isinstance(comb, Bomb):
            self.magnification *= 2
        # 胜负判断
        if len(cur.hand) == 0:
            self.phase = Phase.FINISHED
            self.winner_id = cur.user_id
            return True, f"{cur.nickname} 打完了所有牌，游戏结束！", comb
        # 下一位
        self.current_index = (self.current_index + 1) % 3
        return True, f"{cur.nickname} 出了 {comb.name} {cards}", comb

    def pass_turn(self, user_id: str) -> tuple[bool, str]:
        if self.phase != Phase.PLAY:
            return False, "现在不是出牌阶段"
        cur = self.players[self.current_index]
        if cur.user_id != user_id:
            return False, f"还没轮到你哦，现在是 {cur.nickname}"
        if self.current_index == self.last_player_index or \
                isinstance(self.last_comb, NotACombination):
            return False, "这是你的回合，不可以不出"
        name = cur.nickname
        self.current_index = (self.current_index + 1) % 3
        # 如果轮回到最近出牌者，清空牌面进入自由出牌
        if self.current_index == self.last_player_index:
            self.last_comb = NotACombination()
            self.last_cards = CardSet()
        return True, f"{name} 选择不出"

    # ------------------------------------------------------------------
    # 结算（纯文本，不含欢乐豆结算；欢乐豆由 Command 层调用 beans_mgr.settle）
    # ------------------------------------------------------------------
    def settle_summary(self) -> dict:
        """返回结算数据供上层使用：winner_is_landlord / landlord_id / farmer_ids / amount。"""
        if self.phase != Phase.FINISHED or not self.winner_id or self.landlord_index < 0:
            return {}
        landlord = self.players[self.landlord_index]
        farmers = [p for p in self.players if not p.is_landlord]
        return {
            "winner_is_landlord": self.find_player(self.winner_id).is_landlord,
            "landlord_id": landlord.user_id,
            "farmer_ids": [p.user_id for p in farmers],
            "amount": self.basic_bet * self.magnification,
            "magnification": self.magnification,
            "nicknames": {p.user_id: p.nickname for p in self.players},
        }
