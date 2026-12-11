# VelocityAuth 验证

连接 VelocityAuth（Velocity 插件），在群里完成验证码验证，并提供玩家信息与服务器统计查询。需要 AstrBot 4.30.0 或更高版本。

![:name](https://count.getloli.com/@astrbot_plugin_velocity_auth?name=astrbot_plugin_velocity_auth&theme=moebooru&padding=7&offset=0&align=top&scale=1&pixelated=1&darkmode=auto)

> [!note]
> 配套 Velocity 端插件提供 bot WebSocket 通道（协议 v1）：一次性配对码建立互信，之后用
> Ed25519 + X25519 + AES-256-GCM 通信，无需 TLS。

## 主要功能

- 群内验证，玩家在游戏里发起验证后，在群里发送验证码即可完成绑定
- 玩家查询，按游戏 ID / UUID / 渠道账号查询账号详情（绑定渠道、最近 IP、游戏身份、累计在线时长等）
- 服务器统计，查看账号总数、各渠道绑定数以及近 24 小时 / 7 天 / 30 天的注册与登录数
- 多服务器，每个服务器模板独立连接、独立配置验证群与管理会话
- 图片渲染，查询结果默认渲染为图片，渲染不可用时自动降级为文本
- **管理后台**（WebUI 页面），仪表盘（日活/月活趋势）、账号管理（搜索筛选、详情、锁定/改密/踢下线/解绑/删除）、审计日志

> 管理后台需要 Velocity 端开启 `bot.query.enabled`（读）与 `bot.admin.enabled`（写）。
> 写操作全部落审计，`bot.admin.read-only: true` 可先把后台当只读监控用。

## 命令

| 命令 | 说明 |
| --- | --- |
| `vauth 会话` | 查看当前会话 UMO，用于填写验证会话 / 管理会话 |
| `vauth 查询 <游戏ID\|渠道账号>` | 查询玩家信息，直接填游戏 ID 或渠道账号（如 QQ 号）即可 |
| `vauth 统计 [模板名]` | 查看服务器统计 |
| `vauth 状态 [模板名]` | 查看连接、配对、待验证码与最近错误 |
| `vauth 重连 [模板名]` | 强制重连并重新握手 |
| `vauth 帮助` | 显示命令列表 |

`vauth 查询` 也支持显式指定查询方式：`name:玩家名`、`uuid:…`、`ip:1.2.3.4`、`qq:10001`。
按渠道账号或 IP 查询会反查命中的账号：唯一命中直接展示玩家详情，多个命中则列出账号名。

管理命令仅在「管理会话 UMO 列表」中的会话可用；默认不额外要求 AstrBot 管理员。

## 管理后台

插件在 AstrBot WebUI 中声明了一个视图（`views/dashboard`），可从插件详情页的「插件行为 → 页面」打开。
进入 WebUI 本身已经过认证，页面不再单独要求登录。

| 页面 | 内容 |
| --- | --- |
| 仪表盘 | 账号总数 / 状态分布、当前在线、日活 / 周活 / 月活、每日活跃趋势、渠道绑定与登录/注册窗口统计 |
| 账号管理 | 按名称 / UUID / IP / 绑定标识搜索，按状态与在线筛选、排序、分页；详情含绑定、身份、登录时间和累计在线时长；支持锁定/解锁、重置密码、踢下线、清除会话保持、解绑渠道、删除账号 |
| 审计日志 | 按动作 / 来源 / 操作者 / 起始时间筛选，分页查看；写操作会记录操作者与 bot 客户端 id |

> 需要 Velocity 端 `bot.query.enabled: true`。写操作还需要 `bot.admin.enabled: true`；
> 未启用时页面自动进入只读模式（只显示详情，不显示管理按钮）。
> 若 Velocity 端配置了 `bot.admin.read-only: true`，写操作会返回「只读模式」。
> 若配置了 `bot.admin.clients` 白名单，记得把本插件的 `client_id` 加进去。

后台数据来自 `query.*` / `admin.*` 协议消息（VelocityAuth 0.4.0+）。老版本服务端只会显示
「服务端未启用查询接口」的提示，不影响原有的群内验证与命令功能。

VelocityAuth 服务端返回 `online_seconds` 时，WebUI 账号详情和 `vauth 查询` 均显示累计在线时长。

## 配置说明

> 支持添加多服务器，每个服务器模板对应一个 VelocityAuth 插件实例。以下仅说明重要配置。

### 服务器模板

- **模板名称** - 用于命令里选择服务器（如 `vauth 统计 生存服`），需唯一
- **服务器地址 / 端口** - 对应 VelocityAuth 的 `bot.listen` / `bot.port`
- **bot 实例标识 / bot 密钥标识** - 对应 `client_id` / `client_key_id`，保持稳定即可
- **渠道 id** - 对应 VelocityAuth 里配置的渠道（如 `qq`），验证码只发给该渠道的会话
- **首次配对** - 服主执行 `/velocityauth pair new` 后，把 `pairing_id` 与 `pairing_code` 填入
- **验证会话 UMO 列表** - 监听这些会话来收验证码
- **管理会话 UMO 列表** - 只有这些会话能使用管理命令
- **验证码匹配方式** - `contains` 消息包含验证码即命中，`exact` 要求整条消息就是验证码
- **验证成功/失败提示** - 群内回执文案，支持 `{name}`、`{subject}`、`{code}`、`{server}`

会话 UMO 可在目标会话发送 `vauth 会话` 获取，形如 `aiocqhttp:GroupMessage:123456`。

### QQ 官机验证

- 将官机 QQ 群或 QQ 单聊的 UMO 加入「验证会话 UMO 列表」。同一个 QQ 渠道模板可以同时填写官机群和 OneBot 群。
- 在 AstrBot 4.30.4 或更高版本中启用 QQ 官机增强 0.3.0 或更高版本。玩家发送验证码后，VelocityAuth 通过插件服务立即查询映射，缺少可用结果时每秒重试，最多等待 8 秒。验证码取消、过期或已被处理时会停止等待。
- 默认使用「手动录入」且「已确认」的记录。需要让玩家首次发言时生成的自动确认映射直接用于验证，可在服务器模板开启「允许自动确认的 QQ 映射用于验证」，并在 QQ 官机增强开启消息自动匹配和自动确认。自动匹配会根据头像、昵称等信息推断 QQ 号。
- 两种接入都以真实 QQ 号作为绑定标识。找回密码、解绑和注销账号时，请使用已绑定的 QQ 发送验证码，并将 VelocityAuth 服务端更新到 0.5.2 或更新版本以启用身份核对。

> [!important]
> 玩家需要 **@机器人** 或加唤醒词（默认 `/`）发送验证码——AstrBot 只会把唤醒机器人的消息交给插件。
> 建议在 VelocityAuth 的验证提示里直接带上唤醒词，例如「请在群里发送 `/验证码`」。

配对成功后，插件会把双方密钥固化到 `data/plugin_data/astrbot_plugin_velocity_auth/servers.json`
（权限 0600），并自动清空配置里的配对码，不需要手动处理。

### 其他配置

| 配置组 | 说明 |
| --- | --- |
| 图片渲染与字体 | 是否渲染为图片、中文字体目录、是否允许自动下载字体 |
| 连接与心跳 | 初始 / 最大重连间隔、心跳间隔、查询超时 |
| 管理指令 | 是否额外要求 AstrBot 管理员、列表最多展示行数 |

## 依赖

依赖写在 `requirements.txt` 中：

- `aiohttp`：WebSocket 连接
- `cryptography`：Ed25519 / X25519 / HKDF / AES-GCM
- `typst`：渲染查询结果为图片

## 注意事项

- VelocityAuth 侧需要开启 `bot.enabled`；使用查询与统计还要开启 `bot.query.enabled`
- 需要 VelocityAuth **0.2.0 或更高**（该版本移除了正版分支与 `premium_uuid` 字段）；旧版本服务端返回的多余字段会被自动忽略
- 首次配对前插件不会连接；配对码失效后重新执行 `/velocityauth pair new` 并更新配置，再执行 `vauth 重连`
- 中文字体会自动探测系统字体，找不到时按配置尝试下载到插件数据目录；关闭图片渲染则完全不依赖字体
- 渲染失败不会报错给用户，会自动降级为文本输出
