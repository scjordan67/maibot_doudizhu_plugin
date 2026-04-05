# 斗地主插件（麦麦 Bot）

一个适配 **麦麦 Bot (MaiBot)** 插件系统的斗地主插件，核心规则与牌型解析参考自
[kono-dada/doudizhu](https://github.com/kono-dada/doudizhu)（mirai 版）。

## 功能特性

- 完整斗地主规则：单牌 / 对子 / 三张 / 三带一 / 三带一对 / 四带二 / 四带两对 /
  顺子 / 连对 / 飞机 / 飞机带翼 / 飞机带对 / 炸弹 / 王炸；炸弹自动翻倍。
- 命令式交互（稳定、零歧义）。
- AI 仅作为**发牌人 / 裁判 / 托管代打**，不参赛，保证 3 人真人对局体验。
- 每个群独立一桌，同时支持多群并行。
- 私聊缓存：玩家先在私聊给 bot 发 `/手牌`，之后开局时手牌会自动私发。

## 安装

将整个 `doudizhu_plugin/` 目录放入麦麦 Bot 的 `plugins/` 下：

```
plugins/
└── doudizhu_plugin/
    ├── _manifest.json
    ├── plugin.py
    ├── __init__.py
    ├── README.md
    ├── commands/
    │   ├── __init__.py
    │   └── doudizhu_commands.py
    └── core/
        ├── __init__.py
        ├── card.py
        ├── combination.py
        ├── game.py
        ├── ai.py
        └── session_manager.py
```

启动 bot 后，`config/` 下会自动生成 `doudizhu_plugin/config.toml`。

## 命令一览

| 命令 | 作用 |
|---|---|
| `/斗地主 创建` | 在当前群创建一桌 |
| `/斗地主 上桌` | 加入牌桌 |
| `/斗地主 下桌` | 开局前退出 |
| `/斗地主 开始` | 满 3 人后发牌并进入叫地主阶段 |
| `/斗地主 状态` | 查看当前桌面 |
| `/斗地主 结束` | 强制结束当前桌 |
| `/叫地主` `/抢` | 叫 / 抢地主 |
| `/不叫` `/过` | 不叫 / 过牌（出牌阶段即 pass） |
| `/出牌 <牌面>` | 出牌，例：`/出牌 10JQKA`、`/出牌 3334`、`/出牌 大王小王` |
| `/手牌` | 查询自己的手牌（建议私聊 bot 使用） |
| `/托管` | 进入 AI 托管，之后自动出牌 |

### 牌面写法

- 数字：`3 4 5 6 7 8 9 10 J Q K A 2`
- 王：`大王` `小王`（亦可用 `王` 表大王、`鬼` 表小王）
- 忽略空格与分隔符，如 `3 3 3 4` 与 `3334` 等效
- 10 会被当成两个字符自动识别

## 结算

```
得分 = basic_bet × magnification × (地主 2 × / 农民 1 ×)
```

其中 `basic_bet` 由 `config.toml` 配置，炸弹 / 王炸每次翻倍 `magnification *= 2`。
当前版本的 **积分不会持久化**——若需要接入明乃币等经济系统，可在 `game.settle_text()`
前后接入数据库或 `database-api`。

## 与参考实现的差异

| 方面 | mirai 版 kono-dada | 本插件 |
|---|---|---|
| 语言/框架 | Kotlin / mirai | Python / 麦麦 Bot |
| 交互方式 | 群内订阅事件，关键字匹配 | `Command` 组件 + 正则 |
| 牌型解析 | 同 | 完整移植（含飞机带对 / 四带两对） |
| 经济系统 | CoinManager + PlayerData 持久化 | 不做持久化（可扩展） |
| AI | 无 | 新增启发式托管 `/托管` |
| console 管理员命令 | 有 | 由 MaiBot 权限系统负责 |

## 已知限制

- AI 托管策略比较基础：自由回合出最小单张；被动回合按同类型找刚好能压过的；否则 pass。
  没有完整的手牌分解 / 胜率评估。
- `self.message` 的属性在不同麦麦版本可能有差异，`commands/doudizhu_commands.py`
  中的 `_ctx()` 做了多路径兜底。
- 未接入 LLM 解说；如需启用可在 `game.py` 的事件处 hook `llm_api`。
