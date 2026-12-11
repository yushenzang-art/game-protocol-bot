---
name: game-protocol-bot
description: >-
  轻度手游 / 微信小程序小游戏的协议辅助（脱机挂、协议机、游戏机器人、挂机脚本）工程流程：
  目标定性六问、全量抓一次完整登录会话、帧切分、字段语义差分、MVD 最小可运行客户端、
  状态机与节流、录制回放测试、协议升级适配 SOP、手游与小程序双平台适配。
  触发：脱机辅助 / 协议辅助 / 做挂 / 挂机脚本 / 自动打 / 抓包分析游戏协议 / 封包分析 /
  小程序游戏协议 / 手游协议逆向 / 游戏机器人 / 多开挂机 / 协议机 / 脱机挂。
whenToUse: >-
  用户要给某个轻度手游或微信小程序小游戏写脱机辅助、协议机器人、自动化挂机脚本时；
  拿到一份游戏流量要切帧、还原协议、标注字段语义时；已有协议机要加功能、做客户端版本
  升级适配、排查掉线/异常/被封时；要设计这类项目的工程结构、测试与发布流程时。
metadata:
  version: "1.0.0"
  platforms: "dsh,codex,claude-code"
allowed-tools: Bash, Read, Write, Edit, Glob, Grep
---

# 游戏协议辅助工程（脱机 bot）

把一个有状态的服务端当黑盒 API，重建出最小可运行客户端。全流程六阶段，每阶段有硬验收门，过不了不进下一阶段。

## 铁律

1. **先定性，后抓包。** 六问六答没填满，不动任何工具。
2. **第一手材料只抓一次。** 一次完整「启动→登录→进大厅→一个动作→退出」，全量不过滤，抓完立刻冷备份。
3. **协议定义进 `definitions/*.yaml`。** 代码不许手写编解码，只读定义。
4. **流量进 `fixtures/`。** 测试靠回放，不靠猜。
5. **M2 门过不了不进决策层。** 验收标准：不启动游戏客户端，独立登录并在线 30 分钟不被踢。

## 路径约定

本 skill 目录记为 `<SKILL_DIR>`。下文命令里的 `scripts/xxx.py` 指 `<SKILL_DIR>/scripts/xxx.py`，
`references/` 指 `<SKILL_DIR>/references/`，`assets/` 指 `<SKILL_DIR>/assets/`。
执行前先把 `<SKILL_DIR>` 解析成真实绝对路径（本 skill 的安装位置见文末「安装位置」）。

## 安装位置（三端通用）

同一份 `SKILL.md` 直接放进任一 agent 的 skills 目录即可，内容不用改：

| Agent | 目录 |
|---|---|
| DeepSeek Harness | `~/.dsh/skills/game-protocol-bot/` |
| Claude Code | `~/.claude/skills/game-protocol-bot/` |
| Codex | `~/.codex/skills/game-protocol-bot/` |

项目级安装：把整个目录复制到项目根的 `.dsh/skills/`、`.claude/skills/`、`.codex/skills/`。

## 流程总览

| 阶段 | 产出 | 验收门 |
|---|---|---|
| M0 定性 | 六问六答、架构选型 | 六问全填满，架构定死 |
| M1 采集基建 | 抓包插件、回放器、帧统计器 | 能一键录完整会话并重放 |
| M2 协议骨架 | 帧切分、opcode 表、登录、心跳 | 不启客户端独立在线 30 分钟 |
| M3 状态建模 | 字段语义表、世界模型、时间同步 | 能正确解析自身/场景/背包 |
| M4 决策引擎 | 任务队列、规则、状态机 | 自动完成一条完整任务链 |
| M5 稳定与风控 | 节流、抖动、异常恢复 | 连续 12 小时不掉线不异常 |
| M6 多开与运维 | 调度、账号池、监控、升级 SOP | 10 开并行，单机资源可控 |

## M0 定性（10 分钟，桌面上做）

填六问：跑在哪 / 传输层 / 序列化 / 加密 / 会话 / 风控。填完架构自动定：

```
能完全由服务端消息推导业务规则  → 纯脱机（协议机）
强依赖客户端本地物理或渲染状态  → 半脱机（代理转发 + 决策）
两者皆非、只做输入自动化        → 内存/视觉辅助
```

小游戏（页游、小程序、轻度手游）优先纯脱机。详见 `references/01-target-profiling.md`。

## M1 采集

**采集纪律**（违反任何一条就重抓）：进程启动前开始抓；全量不过滤；同步记录操作时间轴；有条件就录屏；抓完冷备份原始文件。

```
# 起采集（HTTP/WS 走代理）
mitmdump -s scripts/capture_addon.py --set capture_dir=fixtures/captures/login_001

# 裸 TCP/UDP 只能落 pcap
dumpcap -i INTERFACE -w fixtures/captures/login_001/raw.pcap
```

各平台具体手法（浏览器 / 小程序 / 安卓 APK / PC 客户端）见 `references/02-capture-playbook.md`。

## M2 切帧

目标：任意一帧都能被正确切分，切出 `长度 / 序号 / 消息号 / 载荷`。

```
python scripts/frame_stats.py fixtures/captures/login_001/stream.bin \
  --len-offset 0 --len-size 2 --endian le --header-size 4 --cmd-size 2
```

脚本会自动试多种长度前缀模型并给每种模型打分，输出帧数、长度分布、opcode 频次与前 10 帧 hex。方法细节（魔数识别、字段边界推断、opcode 聚类）见 `references/03-frame-slicing.md`。

**验收**：不启客户端，独立登录并在线 30 分钟。这一步过了，项目成功率 60%。

## M3 语义（差分法，不猜）

```
① 截全量状态帧  → S0
② 只做一个动作  → S1
③ diff(S0,S1)：变化的字节就是该动作的语义字段
④ 重复 20~30 次，得「动作 → 字段变化」映射表
```

必拿字段优先级：自身（坐标/等级/HP/货币）→ 场景（地图 id、实体列表）→ 服务器时间戳 → 背包。

顺手挖客户端资源包里的配置表（掉落、任务、商店、怪物属性、地图数据），价值高于抓一百次包。引擎定位见 `references/03-frame-slicing.md` 末节。

## M4 引擎（四层，缺一层就塌）

```
决策层（规则/状态机/寻路）   ← 纯逻辑，不碰网络
世界模型（状态快照）
协议编解码（帧/加解密/序列化）
传输层（连接/重连/心跳/限流）
```

四个强制设计点：状态机驱动、请求-响应关联+超时、统一节流+抖动（±30%）、全程结构化日志。

**MVD 最小可运行数据集（只做这 5 样）**：完整登录序列 / 心跳帧 / 一条动作的请求响应对 / 该动作字段语义 / 服务器时间基准。详见 `references/04-engine-and-mvd.md`。

## M5 测试与验证阶梯

```
L1 编解码往返  随机结构 encode→decode 断言相等
L2 帧切分回归  真实字节 → 断言消息序列与快照一致
L3 会话重演    整会话灌本地桩 → 断言状态迁移正确（协议升级最灵敏的哨兵）
L4 影子运行    真实环境只收不发 2 小时，对比解析结果
L5 长稳压测    12/24 小时，统计断线率、异常率
```

验证顺序：影子 → 单动作回放 → 闭环 1 小时 → 12 小时 → 叠任务。核心指标：**服务端视角下你的会话和真实客户端有没有统计学差异**。

## M6 运维（80% 维护量在协议升级）

```
监控发版 → 抓新包 → 跑 L2/L3 定位第一个炸点 → 定点对比新旧样本
→ 只改 definitions/*.yaml → 回归 L1~L3 → 1号灰度2h→3号6h→放量 → 记变更日志
```

标准化后一次小版本升级 2~4 小时修完。完整 SOP 见 `references/05-testing-and-upgrade.md`。

## 双平台差异（项目最大设计点）

一套内核 + 两个适配器，只在「传输 / 登录 / 加密」三层分叉。手游走 APK + TCP/protobuf + frida 明文；小程序走 wxapkg + wss + 微信登录 code（一次性、5 分钟过期，要登录态池）。完整矩阵见 `references/06-platform-matrix.md`。

## 一键起工程

```
python scripts/scaffold.py D:/work/my-bot --name my-bot --adapter both
```

生成完整目录（docs / fixtures / definitions / src / tools / tests / ops）+ YAML 协议定义模板 + 填写好的文档模板 + 可跑的最小骨架。

## 数据清单速查

| 层 | 内容 | 必需 |
|---|---|---|
| A 协议骨架 | 帧格式、opcode 表、握手序列、会话密钥、心跳、错误码 | 是 |
| B 状态语义 | 自身、场景、时间、背包字段映射；离线配置表 | 是 |
| C 决策数据 | 寻路网格、战斗公式、任务链、异常样本库 | 加分 |
| D 风控数据 | 请求间隔下限、设备指纹、时间漂移容忍、行为检测 | 纯脱机必做 |

## 降级路径

| 缺什么 | 降级方案 |
|---|---|
| 加密算法搞不定 | 带回客户端，代理转发加密流量（半脱机） |
| 字段语义标不全 | 只做固定序列回放，不做自适应决策 |
| 心跳机制不明 | 抓着真实连接不放，定期重放心跳 |
| 风控过不去 | 降频到人类水平 + 随机任务顺序 + 不定时下线 |

## 参考文件

- `references/01-target-profiling.md` — 六问六答、架构判定、账号与设备准备
- `references/02-capture-playbook.md` — 四平台采集手册（含证书、pinning、wxapkg、frida）
- `references/03-frame-slicing.md` — 切帧方法、字段推断、语义差分、配置表提取
- `references/04-engine-and-mvd.md` — MVD、四层架构、状态机、节流、代码骨架
- `references/05-testing-and-upgrade.md` — L1~L5 测试、灰度、指标、协议升级 SOP
- `references/06-platform-matrix.md` — 手游 vs 小程序差异矩阵与各自难点
- `assets/definitions/` — frames / opcodes / fields / codec 四个 YAML 模板
- `assets/docs/` — 目标测绘、状态机两份文档模板
- `scripts/scaffold.py` — 一键生成工程骨架
- `scripts/capture_addon.py` — mitmproxy 采集插件（HTTP + WS 落盘 + 时间轴）
- `scripts/frame_stats.py` — 裸流多模型切帧打分 + opcode 频次统计
- `scripts/replay.py` — 录制会话回放器骨架
