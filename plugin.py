"""
斗地主插件 —— 适配 MaiBot / 麦麦 Bot
====================================

参考：kono-dada/doudizhu (mirai 版)

特性
----
* 完整规则：单、对、三、三带一/对、顺子、连对、飞机（带翼/带对）、四带二 / 四带两对、
  炸弹、王炸，按牌型大小比较。
* 命令式交互（默认，不依赖 LLM 语义解析）：
    /斗地主 创建 / 上桌 / 下桌 / 开始 / 状态 / 结束
    /叫地主 /不叫 /抢
    /出牌 <牌面>   /过   /要不起
    /手牌 (建议私聊)
    /欢乐豆 /领豆子
* AI 发牌人：不作为玩家参赛，仅负责发牌、报幕与结算。
* 私聊缓存：玩家先在私聊里发一次 ``/手牌``，插件即可在对局中把手牌私发给他。

作者：Shao Chi （基于 kono-dada/doudizhu 逻辑移植）
"""

from typing import List, Tuple, Type

from src.plugin_system import BasePlugin, ComponentInfo, register_plugin  # type: ignore
from src.plugin_system.base.config_types import ConfigField  # type: ignore

from .commands.doudizhu_commands import (
    BeansCommand,
    BidCommand,
    ClaimBeansCommand,
    CreateGameCommand,
    EndGameCommand,
    HandCommand,
    JoinGameCommand,
    LeaveGameCommand,
    NoBidCommand,
    PlayCommand,
    StartGameCommand,
    StatusCommand,
)


@register_plugin
class DoudizhuPlugin(BasePlugin):
    """斗地主插件主类。"""

    plugin_name = "doudizhu_plugin"
    enable_plugin = True
    dependencies: list = []
    python_dependencies: list = []
    config_file_name = "config.toml"

    config_schema = {
        "plugin": {
            "enabled": ConfigField(
                type=bool, default=True, description="是否启用斗地主插件"
            ),
            "version": ConfigField(
                type=str, default="1.0.0", description="配置版本"
            ),
        },
        "game": {
            "basic_bet": ConfigField(
                type=int, default=200,
                description="底分（结算时 = 底分 × 倍率）。设为 0 则关闭欢乐豆系统，纯玩不计分",
            ),
            "private_hand_required": ConfigField(
                type=bool, default=True,
                description="是否要求玩家先私聊 /手牌 以绑定私聊流",
            ),
        },
    }

    def get_plugin_components(self) -> List[Tuple[ComponentInfo, Type]]:
        return [
            (CreateGameCommand.get_command_info(), CreateGameCommand),
            (JoinGameCommand.get_command_info(), JoinGameCommand),
            (LeaveGameCommand.get_command_info(), LeaveGameCommand),
            (StartGameCommand.get_command_info(), StartGameCommand),
            (EndGameCommand.get_command_info(), EndGameCommand),
            (StatusCommand.get_command_info(), StatusCommand),
            (BidCommand.get_command_info(), BidCommand),
            (NoBidCommand.get_command_info(), NoBidCommand),
            (PlayCommand.get_command_info(), PlayCommand),
            (HandCommand.get_command_info(), HandCommand),
            (BeansCommand.get_command_info(), BeansCommand),
            (ClaimBeansCommand.get_command_info(), ClaimBeansCommand),
        ]
