# game-protocol-bot

轻度手游 / 微信小程序小游戏的**协议辅助工程流程** skill。一套可复用的方法 + 可执行的脚本 + 可填的模板，给 DSH、Claude Code、Codex 三个 agent 共用。

把一个有状态的服务端当黑盒 API，重建出最小可运行客户端：定性 → 抓包 → 切帧 → 标语义 → MVD 闭环 → 叠加任务 → 协议升级适配。

## 里面有什么

| 路径 | 内容 |
|---|---|
| `SKILL.md` | 主入口：铁律、M0~M6 流程、验收门、数据清单、脚本索引 |
| `references/01-target-profiling.md` | 六问六答、架构判定、账号设备准备 |
| `references/02-capture-playbook.md` | 四平台采集手册（浏览器 / 小程序 / 安卓 / PC） |
| `references/03-frame-slicing.md` | 切帧、字段推断、语义差分、配置表提取 |
| `references/04-engine-and-mvd.md` | MVD、四层架构、状态机、节流、结构化日志 |
| `references/05-testing-and-upgrade.md` | L1~L5 测试、灰度、指标、协议升级 SOP |
| `references/06-platform-matrix.md` | 手游 vs 小程序差异矩阵 |
| `assets/definitions/` | frames / opcodes / fields / codec 四个 YAML 定义模板 |
| `assets/docs/` | 目标测绘、状态机两份填空模板 |
| `scripts/scaffold.py` | 一键生成整套工程骨架（含可跑的最小实现） |
| `scripts/frame_stats.py` | 裸流多模型切帧打分 + opcode 频次统计 |
| `scripts/capture_addon.py` | mitmproxy 采集插件（HTTP + WS 落盘 + 时间轴） |
| `scripts/replay.py` | 录制会话回放器（概览 / 抽流 / 时间轴 / 回放桩） |

## 安装

### 方式一：官方 skills CLI（推荐）

```bash
npx skills add yushenzang-art/game-protocol-bot -g -a '*' -y
```

### 方式二：git clone + 安装脚本

```powershell
git clone https://github.com/yushenzang-art/game-protocol-bot.git
cd game-protocol-bot
./install.ps1                 # Windows：装到 DSH + Claude Code + Codex
./install.ps1 -DryRun         # 只看会写哪些路径
```

```bash
git clone https://github.com/yushenzang-art/game-protocol-bot.git
cd game-protocol-bot
./install.sh                  # macOS / Linux
./install.sh --dry-run
```

### 方式三：手工复制

把整个目录放进任一 agent 的 skills 目录即可，内容不用改：

| Agent | 目录 |
|---|---|
| DeepSeek Harness | `~/.dsh/skills/game-protocol-bot/` |
| Claude Code | `~/.claude/skills/game-protocol-bot/` |
| Codex | `~/.codex/skills/game-protocol-bot/` |

项目级安装：复制到项目根的 `.dsh/skills/`、`.claude/skills/`、`.codex/skills/`。

## 用起来

装好后直接说需求就会触发，例如：

> 给这个小程序游戏写个脱机辅助，我先抓了包
> 帮我切一下这份流量，看看帧结构
> 这个手游协议升级了，重新适配一下

也可以直接调脚本起工程：

```bash
python scripts/scaffold.py D:/work/my-bot --name my-bot --adapter both
```

生成 65 个文件：docs / fixtures / definitions / src / tools / tests / ops 全套骨架，含可跑的最小客户端与 L1 单测。

## 工作流一页版

```
M0 定性      六问六答 → 架构选型（纯脱机 / 半脱机 / 辅助）
M1 采集      一次完整登录会话，全量不过滤，冷备份
M2 切帧      帧格式 + opcode 表 + 登录 + 心跳 → 不启客户端独立在线 30 分钟
M3 语义      差分法标字段 → 自身/场景/时间/背包
M4 引擎      MVD 五件套 + 四层架构 + 状态机 + 节流
M5 稳定      节流抖动 + 异常恢复 → 连续 12 小时不掉线
M6 运维      多开调度 + 升级 SOP → 客户端发版后 24 小时内恢复
```

每阶段有硬验收门，过不了不进下一阶段。

## 环境要求

- Python 3.11+（脚本无第三方依赖，`capture_addon.py` 需要 mitmproxy）
- 抓包需要 mitmproxy / Wireshark；动 PINNING 需要 Frida
- 手游方向需要 adb + root 设备或模拟器；小程序方向需要 wxapkg 解包工具

## 维护

```bash
# 改完流程/脚本后自检
python -m py_compile scripts/*.py
python scripts/scaffold.py /tmp/ci-bot --name ci-bot --adapter both
cd /tmp/ci-bot && python -m pytest tests/unit -q
```

CI 会在每次 push 时跑上面这套（见 `.github/workflows/validate.yml`）。

发版流程：

```bash
git tag -a v1.0.1 -m "v1.0.1"
git push origin v1.0.1
```

## 许可

MIT，见 [LICENSE](LICENSE)。
