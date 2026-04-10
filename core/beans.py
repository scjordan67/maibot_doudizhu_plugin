"""
欢乐豆系统
==========

设计参考 kono-dada/doudizhu 的 CoinManager + PlayerData。

* 每位玩家有初始欢乐豆 ``INITIAL_BEANS``（默认 1000）。
* 每局结算：地主赢 = 地主 +2×底注，农民各 -1×底注；农民赢反之。
* 欢乐豆耗尽后可用 ``/领豆子`` 申请补助（每次补到 200，24 h 一次）。
* 数据保存在内存 dict，重启清零。
  若需持久化，在 ``BeansManager.save/load`` 里接入 ``database-api`` 即可。
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple

INITIAL_BEANS = 1000
SUBSIDY_AMOUNT = 500          # 补助金额
SUBSIDY_THRESHOLD = 200       # 低于此值才能领补助
SUBSIDY_COOLDOWN = 86400      # 24 h 冷却（秒）


@dataclass
class PlayerStats:
    user_id: str
    nickname: str = "玩家"
    beans: int = INITIAL_BEANS
    win_times: int = 0
    game_times: int = 0
    last_subsidy: float = 0.0   # unix timestamp


class BeansManager:
    def __init__(self):
        self._data: Dict[str, PlayerStats] = {}

    def get(self, user_id: str, nickname: str = "玩家") -> PlayerStats:
        if user_id not in self._data:
            self._data[user_id] = PlayerStats(user_id=user_id, nickname=nickname)
        else:
            # 更新昵称（以最新一次为准）
            if nickname and nickname != "玩家":
                self._data[user_id].nickname = nickname
        return self._data[user_id]

    # ------------------------------------------------------------------
    # 游戏结算
    # ------------------------------------------------------------------
    def settle(
        self,
        landlord_id: str,
        farmer_ids: list[str],
        winner_is_landlord: bool,
        amount: int,       # basic_bet × magnification
        nicknames: dict[str, str],
        magnification: int = 1,   # 仅用于展示，已包含在 amount 里
    ) -> str:
        """
        结算并返回结算文本。
        ``amount`` = basic_bet × magnification。
        地主赢：地主 +2×amount，农民各 -1×amount（不低于 0）。
        农民赢：反向。
        """
        # 确保记录存在
        for uid in [landlord_id] + farmer_ids:
            self.get(uid, nicknames.get(uid, "玩家"))
            self._data[uid].game_times += 1

        if winner_is_landlord:
            self._data[landlord_id].win_times += 1
            self._data[landlord_id].beans += amount * 2
            for fid in farmer_ids:
                self._data[fid].beans = max(0, self._data[fid].beans - amount)
            ll = self._data[landlord_id]
            f0, f1 = [self._data[fid] for fid in farmer_ids]
            return (
                f"👑 地主 {ll.nickname} 获胜！\n"
                f"  {ll.nickname}  +{amount * 2} 豆 → {ll.beans} 豆\n"
                f"  {f0.nickname}  -{amount} 豆 → {f0.beans} 豆\n"
                f"  {f1.nickname}  -{amount} 豆 → {f1.beans} 豆"
            )
        else:
            for fid in farmer_ids:
                self._data[fid].win_times += 1
                self._data[fid].beans += amount
            self._data[landlord_id].beans = max(
                0, self._data[landlord_id].beans - amount * 2
            )
            ll = self._data[landlord_id]
            f0, f1 = [self._data[fid] for fid in farmer_ids]
            return (
                f"🌾 农民获胜！\n"
                f"  {f0.nickname}  +{amount} 豆 → {f0.beans} 豆\n"
                f"  {f1.nickname}  +{amount} 豆 → {f1.beans} 豆\n"
                f"  {ll.nickname}  -{amount * 2} 豆 → {ll.beans} 豆"
            )

    # ------------------------------------------------------------------
    # 补助
    # ------------------------------------------------------------------
    def claim_subsidy(self, user_id: str, nickname: str = "玩家") -> Tuple[bool, str]:
        stats = self.get(user_id, nickname)
        if stats.beans >= SUBSIDY_THRESHOLD:
            return False, f"你还有 {stats.beans} 豆，不需要补助哦 🫘"
        now = time.time()
        remaining = SUBSIDY_COOLDOWN - (now - stats.last_subsidy)
        if remaining > 0:
            h = int(remaining // 3600)
            m = int((remaining % 3600) // 60)
            return False, f"补助冷却中，还需等待 {h}h{m}m 才能再次领取"
        stats.beans += SUBSIDY_AMOUNT
        stats.last_subsidy = now
        return True, (
            f"💰 发放补助 {SUBSIDY_AMOUNT} 豆！\n"
            f"当前余额：{stats.beans} 豆"
        )

    def can_afford(self, user_id: str, amount: int) -> bool:
        return self.get(user_id).beans >= amount


# 单例
beans_mgr = BeansManager()
