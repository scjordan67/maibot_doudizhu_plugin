"""
斗地主命令组件
==============

这里定义所有玩家能直接输入的命令。所有命令都以 **命令式** 风格使用，
核心游戏状态保存在 ``core.session_manager.manager`` 单例里。

命令一览
---------

* ``/斗地主 创建``    —— 在当前群创建一桌斗地主
* ``/斗地主 上桌``    —— 加入当前群的桌
* ``/斗地主 下桌``    —— 开局前退出
* ``/斗地主 开始``    —— 三人满员后开牌
* ``/斗地主 状态``    —— 查看当前桌
* ``/斗地主 结束``    —— 强行结束（群管理员/机器人主人）
* ``/手牌``           —— 私聊 bot 时查询自己当前手牌
* ``/叫地主`` / ``/抢`` / ``/不叫``  —— 叫/抢地主阶段
* ``/出牌 <牌面>``   —— 出牌（如 ``/出牌 10JQKA``）
* ``/过`` / ``/要不起`` —— 不要
* ``/托管``           —— 把自己切换为 AI 托管
"""

from __future__ import annotations

from typing import Optional, Tuple

from src.plugin_system import BaseCommand  # type: ignore
from src.plugin_system.apis import send_api  # type: ignore

from ..core import (
    Bomb,
    GameSession,
    Phase,
    deserialize_cards,
    find_combination,
    manager,
)
from ..core.ai import auto_play


# ----------------------------------------------------------------------
# 统一的上下文取值工具 —— 兼容不同版本 maimai 的 self.message 结构
# ----------------------------------------------------------------------
def _ctx(self) -> dict:
    """从 BaseCommand 中取出 stream_id / user_id / nickname / is_group。"""
    msg = getattr(self, "message", None)
    out = {"stream_id": None, "user_id": None, "nickname": "玩家", "is_group": False}

    # stream_id 可能在 chat_stream.stream_id 或 message_info.message_stream.stream_id
    for path in (
        lambda: msg.chat_stream.stream_id,
        lambda: msg.message_info.message_stream.stream_id,
        lambda: msg.chat_info.stream_id,
        lambda: self.chat_stream.stream_id,
    ):
        try:
            sid = path()
            if sid:
                out["stream_id"] = str(sid)
                break
        except Exception:
            continue

    # user_id / nickname
    for path in (
        lambda: (msg.user_info.user_id, msg.user_info.user_nickname),
        lambda: (msg.message_info.user_info.user_id,
                 msg.message_info.user_info.user_nickname),
        lambda: (self.user_info.user_id, self.user_info.user_nickname),
    ):
        try:
            uid, nick = path()
            if uid:
                out["user_id"] = str(uid)
                out["nickname"] = nick or out["nickname"]
                break
        except Exception:
            continue

    # is_group：存在 group_info 即认为在群里
    for path in (
        lambda: bool(msg.group_info and msg.group_info.group_id),
        lambda: bool(msg.message_info.group_info.group_id),
    ):
        try:
            if path():
                out["is_group"] = True
                break
        except Exception:
            continue

    return out


async def _reply(self, text: str) -> None:
    """优先使用 self.send_text；失败则 fallback 到 send_api。"""
    try:
        await self.send_text(text)
        return
    except Exception:
        pass
    ctx = _ctx(self)
    if ctx["stream_id"]:
        try:
            await send_api.text_to_stream(text=text, stream_id=ctx["stream_id"])
        except Exception:
            pass


async def _send_private(user_id: str, text: str) -> bool:
    sid = manager.get_private_stream(user_id)
    if not sid:
        return False
    try:
        await send_api.text_to_stream(text=text, stream_id=sid)
        return True
    except Exception:
        return False


def _format_hand(p) -> str:
    return f"[{p.nickname}] 当前手牌({len(p.hand)})：{p.hand.to_sorted_string()}"


def _require_group(ctx) -> Optional[str]:
    if not ctx["is_group"]:
        return "斗地主要在群聊里开局哦～"
    if not ctx["stream_id"]:
        return "无法识别群聊上下文，请稍后再试"
    return None


# ======================================================================
# 建桌 / 加入 / 开始 / 结束
# ======================================================================
class CreateGameCommand(BaseCommand):
    command_name = "dou_create"
    command_description = "创建一桌斗地主"
    command_pattern = r"^/斗地主\s*创建$"

    async def execute(self) -> Tuple[bool, Optional[str], bool]:
        ctx = _ctx(self)
        err = _require_group(ctx)
        if err:
            await _reply(self, err)
            return True, err, True
        if manager.get_game(ctx["stream_id"]):
            await _reply(self, "这个群已经有一桌斗地主在进行中啦")
            return True, "exists", True
        basic_bet = self.get_config("game.basic_bet", 200)
        manager.create_game(ctx["stream_id"], basic_bet=basic_bet)
        await _reply(
            self,
            "🎴 斗地主开局！发送 /斗地主 上桌 加入，满 3 人后发送 /斗地主 开始 正式开牌～",
        )
        return True, "created", True


class JoinGameCommand(BaseCommand):
    command_name = "dou_join"
    command_description = "加入当前群的斗地主"
    command_pattern = r"^/斗地主\s*上桌$"

    async def execute(self) -> Tuple[bool, Optional[str], bool]:
        ctx = _ctx(self)
        err = _require_group(ctx)
        if err:
            await _reply(self, err)
            return True, err, True
        game = manager.get_game(ctx["stream_id"])
        if not game:
            await _reply(self, "还没有人创建游戏哦，先发 /斗地主 创建")
            return True, "no game", True
        ok = game.add_player(ctx["user_id"], ctx["nickname"])
        if not ok:
            await _reply(self, "人满了或者你已经在桌上啦")
        else:
            manager.bind_user(ctx["user_id"], ctx["stream_id"])
            names = "、".join(p.nickname for p in game.players)
            await _reply(self, f"✅ {ctx['nickname']} 上桌成功\n当前玩家：{names}（{len(game.players)}/3）")
        return True, "join", True


class LeaveGameCommand(BaseCommand):
    command_name = "dou_leave"
    command_description = "斗地主开局前下桌"
    command_pattern = r"^/斗地主\s*下桌$"

    async def execute(self) -> Tuple[bool, Optional[str], bool]:
        ctx = _ctx(self)
        err = _require_group(ctx)
        if err:
            await _reply(self, err)
            return True, err, True
        game = manager.get_game(ctx["stream_id"])
        if not game:
            await _reply(self, "当前群没有斗地主游戏")
            return True, "no game", True
        if game.remove_player(ctx["user_id"]):
            manager.unbind_user(ctx["user_id"])
            await _reply(self, f"{ctx['nickname']} 下桌成功")
        else:
            await _reply(self, "已经开局啦，中途不能下桌哦")
        return True, "leave", True


class StartGameCommand(BaseCommand):
    command_name = "dou_start"
    command_description = "满 3 人后开牌"
    command_pattern = r"^/斗地主\s*开始$"

    async def execute(self) -> Tuple[bool, Optional[str], bool]:
        ctx = _ctx(self)
        err = _require_group(ctx)
        if err:
            await _reply(self, err)
            return True, err, True
        game = manager.get_game(ctx["stream_id"])
        if not game:
            await _reply(self, "当前群没有斗地主游戏")
            return True, "no game", True
        if game.phase != Phase.PREPARE:
            await _reply(self, "游戏已经开始了哦")
            return True, "already", True
        if not game.is_full():
            names = "、".join(p.nickname for p in game.players)
            await _reply(self, f"人数不够（{len(game.players)}/3），当前：{names}")
            return True, "not full", True

        game.deal()
        game.start_bid()
        # 推送手牌给每位玩家（私聊若已缓存则私发，否则群里用 @ 提示）
        lines = ["🎴 开牌啦！底牌已放好，现在进入叫地主阶段。"]
        for p in game.players:
            if not await _send_private(p.user_id, f"你的手牌：\n{p.hand.to_sorted_string()}"):
                lines.append(f"[{p.nickname}] 请先私聊 /手牌 绑定私聊，再查看手牌")
        cur = game.players[game.current_index]
        lines.append(f"请 {cur.nickname} 选择：/叫地主 或 /不叫")
        await _reply(self, "\n".join(lines))
        return True, "started", True


class EndGameCommand(BaseCommand):
    command_name = "dou_end"
    command_description = "强制结束斗地主"
    command_pattern = r"^/斗地主\s*结束$"

    async def execute(self) -> Tuple[bool, Optional[str], bool]:
        ctx = _ctx(self)
        err = _require_group(ctx)
        if err:
            await _reply(self, err)
            return True, err, True
        if not manager.get_game(ctx["stream_id"]):
            await _reply(self, "当前群没有进行中的斗地主")
            return True, "no game", True
        manager.end_game(ctx["stream_id"])
        await _reply(self, "🛑 斗地主已结束")
        return True, "ended", True


class StatusCommand(BaseCommand):
    command_name = "dou_status"
    command_description = "查询斗地主桌面"
    command_pattern = r"^/斗地主\s*状态$"

    async def execute(self) -> Tuple[bool, Optional[str], bool]:
        ctx = _ctx(self)
        err = _require_group(ctx)
        if err:
            await _reply(self, err)
            return True, err, True
        game = manager.get_game(ctx["stream_id"])
        if not game:
            await _reply(self, "当前群没有进行中的斗地主")
            return True, "no game", True
        lines = [f"阶段：{game.phase.value}  倍率：x{game.magnification}"]
        for i, p in enumerate(game.players):
            flag = "👑地主" if p.is_landlord else "农民"
            arrow = " ⬅️ 当前" if i == game.current_index and game.phase != Phase.PREPARE else ""
            lines.append(f"{flag} {p.nickname} 剩 {len(p.hand)} 张{arrow}")
        if game.last_cards:
            lines.append(f"上一手：{game.last_cards}  ({game.last_comb.name})")
        await _reply(self, "\n".join(lines))
        return True, "status", True


# ======================================================================
# 叫地主阶段
# ======================================================================
class BidCommand(BaseCommand):
    command_name = "dou_bid"
    command_description = "叫地主 / 抢地主"
    command_pattern = r"^/(?:叫地主|抢地主|抢|叫)$"

    async def execute(self) -> Tuple[bool, Optional[str], bool]:
        ctx = _ctx(self)
        game = manager.game_of_user(ctx["user_id"]) if ctx["user_id"] else None
        if not game:
            await _reply(self, "你不在任何一桌斗地主里")
            return True, "no game", True
        ok, text = game.bid(ctx["user_id"], True)
        await _reply(self, text)
        if ok and game.phase == Phase.PLAY:
            landlord = game.players[game.landlord_index]
            await _send_private(
                landlord.user_id,
                f"你是地主了，地主牌：{game.di_zhu_pai}\n你的手牌：\n{landlord.hand.to_sorted_string()}",
            )
        return True, "bid", True


class NoBidCommand(BaseCommand):
    command_name = "dou_no_bid"
    command_description = "不叫地主"
    command_pattern = r"^/(?:不叫|不要|pass|过)$"

    async def execute(self) -> Tuple[bool, Optional[str], bool]:
        ctx = _ctx(self)
        game = manager.game_of_user(ctx["user_id"]) if ctx["user_id"] else None
        if not game:
            await _reply(self, "你不在任何一桌斗地主里")
            return True, "no game", True
        if game.phase == Phase.BID:
            ok, text = game.bid(ctx["user_id"], False)
            await _reply(self, text)
            return True, "no bid", True
        elif game.phase == Phase.PLAY:
            ok, text = game.pass_turn(ctx["user_id"])
            await _reply(self, text)
            if ok:
                cur = game.players[game.current_index]
                await _reply(self, f"轮到 {cur.nickname} 出牌")
            return True, "pass", True
        await _reply(self, "现在没到你可以 pass 的时候")
        return True, "wrong phase", True


# ======================================================================
# 出牌 & 查手牌
# ======================================================================
class PlayCommand(BaseCommand):
    command_name = "dou_play"
    command_description = "出牌，格式：/出牌 10JQKA"
    command_pattern = r"^/(?:出牌|出)\s+(?P<cards>\S+.*)$"

    async def execute(self) -> Tuple[bool, Optional[str], bool]:
        ctx = _ctx(self)
        game = manager.game_of_user(ctx["user_id"]) if ctx["user_id"] else None
        if not game:
            await _reply(self, "你不在任何一桌斗地主里")
            return True, "no game", True
        raw = (self.matched_groups or {}).get("cards", "").strip()
        cards = deserialize_cards(raw)
        ok, text, comb = game.play_cards(ctx["user_id"], cards)
        if not ok:
            await _reply(self, text)
            return True, "fail", True
        lines = [text]
        if comb is not None and isinstance(comb, Bomb):
            lines.append(f"💣 倍率翻倍！当前倍率 x{game.magnification}")
        player = game.find_player(ctx["user_id"])
        if player and 0 < len(player.hand) <= 2:
            lines.append(f"⚠️ {player.nickname} 只剩 {len(player.hand)} 张牌了！")
        if game.phase == Phase.FINISHED:
            lines.append(game.settle_text())
            manager.end_game(ctx["stream_id"] or game.group_stream_id)
        else:
            cur = game.players[game.current_index]
            lines.append(f"轮到 {cur.nickname} 出牌")
        await _reply(self, "\n".join(lines))
        if player and len(player.hand) > 0:
            await _send_private(player.user_id,
                                f"你剩余：{player.hand.to_sorted_string()}")
        return True, "played", True


class HandCommand(BaseCommand):
    command_name = "dou_hand"
    command_description = "查看自己的手牌（建议私聊使用）"
    command_pattern = r"^/手牌$"

    async def execute(self) -> Tuple[bool, Optional[str], bool]:
        ctx = _ctx(self)
        if ctx["user_id"] and ctx["stream_id"] and not ctx["is_group"]:
            # 私聊：缓存 stream_id 便于后续私发
            manager.set_private_stream(ctx["user_id"], ctx["stream_id"])
        game = manager.game_of_user(ctx["user_id"]) if ctx["user_id"] else None
        if not game:
            await _reply(self, "你不在任何一桌斗地主里。在群里 /斗地主 创建 开局吧！")
            return True, "no game", True
        p = game.find_player(ctx["user_id"])
        if not p:
            await _reply(self, "没找到你的手牌")
            return True, "no player", True
        if ctx["is_group"]:
            sent = await _send_private(p.user_id, _format_hand(p))
            if sent:
                await _reply(self, f"{p.nickname}，手牌已私聊发送，请查看～")
            else:
                await _reply(self, f"{p.nickname}，请先私聊我发 /手牌 绑定私聊后再查看手牌哦")
        else:
            await _reply(self, _format_hand(p))
        return True, "ok", True


# ======================================================================
# AI 托管
# ======================================================================
class AutoPlayCommand(BaseCommand):
    command_name = "dou_auto"
    command_description = "把自己的出牌切换为 AI 托管"
    command_pattern = r"^/托管$"

    async def execute(self) -> Tuple[bool, Optional[str], bool]:
        ctx = _ctx(self)
        game = manager.game_of_user(ctx["user_id"]) if ctx["user_id"] else None
        if not game:
            await _reply(self, "你不在任何一桌斗地主里")
            return True, "no game", True
        p = game.find_player(ctx["user_id"])
        if not p:
            await _reply(self, "没找到你的信息")
            return True, "no player", True
        p.auto_play = True
        await _reply(self, f"🤖 {p.nickname} 已进入 AI 托管模式（在轮到自己时系统会自动出牌）")

        # 立即尝试托管代打一次
        if game.phase == Phase.PLAY and game.players[game.current_index] is p:
            choice = auto_play(p.hand, game.last_comb)
            if choice is None:
                ok, text = game.pass_turn(p.user_id)
                await _reply(self, f"[托管] {text}")
            else:
                ok, text, comb = game.play_cards(p.user_id, choice)
                await _reply(self, f"[托管] {text}")
                if game.phase == Phase.FINISHED:
                    await _reply(self, game.settle_text())
                    manager.end_game(ctx["stream_id"] or game.group_stream_id)
        return True, "auto", True
