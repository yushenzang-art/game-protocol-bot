# 04 引擎与 MVD（M4）

## MVD 最小可运行数据集（只做 5 样）

```
1. 完整登录序列（固定模板 + 账号参数化）
2. 心跳帧（固定模板 + 时间戳参数）
3. 一条业务动作的请求/响应样本对
4. 该动作涉及字段的语义映射
5. 服务器时间基准（一次时间同步）
```

有这 5 样就能写出「登录 → 移动 → 心跳保活 → 退出」。**先跑通闭环，再一个个加动作。** 一上来想拿全量数据的人会陷在抓包泥潭。

## 四层架构

```
┌─────────────────────────────────────┐
│ 决策层（规则 / 状态机 / 寻路）        │  ← 纯逻辑，不碰网络
├─────────────────────────────────────┤
│ 世界模型（World Model）              │  ← 内存里的状态快照
├─────────────────────────────────────┤
│ 协议编解码（帧 / 加解密 / 序列化）    │  ← 只读 definitions/*.yaml
├─────────────────────────────────────┤
│ 传输层（连接 / 重连 / 心跳 / 限流）   │  ← 唯一的 socket 出口
└─────────────────────────────────────┘
```

分层铁律：**socket 只出现在传输层**；决策层只读世界模型、只发意图。

## 会话状态机

```
CONNECTING → HANDSHAKING → AUTHENTICATING → ONLINE
                                              ├→ BUSY（执行动作，禁止并发发包）
                                              ├→ RECONNECTING（退避重连）
                                              └→ CLOSED
```

规则：
- 只有 `ONLINE` 允许发业务包，`BUSY` 期间入队
- 断线先进 `RECONNECTING`，指数退避（1s→2s→4s→8s，上限 30s），重连后重放登录序列
- 每次状态迁移写一条结构化日志

## 请求-响应关联

```python
# 三种关联方式，按协议能力选
① 序号：帧头带 seq，响应回带同一 seq
② cmd 匹配：同 cmd 的请求与响应配对，用队列保序
③ 请求指纹：hash(请求体) 做 key（无 seq 的协议用）
```

每种都带超时（默认 10s），超时进异常分支，不阻塞后续帧。

## 节流与抖动

```python
MIN_INTERVAL = 0.15      # 秒，从被抓封记录里倒推的服务端下限
JITTER = 0.30            # ±30% 抖动

def next_send_time(last):
    jitter = random.uniform(-JITTER, JITTER)
    return last + MIN_INTERVAL * (1 + jitter)
```

所有发包走统一调度器，业务代码不许自己 sleep。

## 结构化日志

每帧一行 JSON：

```json
{"ts":"2026-12-11T19:02:11.233","session":"s01","dir":"in","opcode":"0x1003",
 "len":44,"hex":"5a4d002c...","decoded":{...},"decision":"move_to(120,340)"}
```

出问题直接按 `session` + `opcode` grep。

## 代码骨架（scaffold 生成）

```
src/bot/
├── config.py            # 环境变量读取，零硬编码
├── transport/
│   ├── base.py          # Transport 抽象：connect/send/recv/close
│   ├── tcp.py           # asyncio raw TCP
│   ├── ws.py            # websockets
│   ├── http.py          # aiohttp 轮询
│   └── quic.py          # aioquic（需要时）
├── codec/
│   ├── frame.py         # 读 definitions/frames.yaml 切帧
│   ├── crypto.py        # 读 definitions/codec.yaml 加解密
│   └── messages.py      # dataclass 消息模型
├── protocol/
│   └── opcodes.py       # 读 definitions/opcodes.yaml，自动生成常量
├── session/
│   ├── machine.py       # 状态机
│   ├── heartbeat.py     # 心跳保活
│   ├── auth.py          # 登录序列
│   └── reconnect.py     # 退避重连
├── world/
│   └── model.py         # 状态快照 + 字段解析
├── brain/
│   ├── task.py          # 任务队列
│   ├── rules.py         # 规则引擎
│   └── pathing.py       # 寻路
└── adapters/
    ├── mobile/          # 手游：证书、frida、签名
    └── miniprogram/     # 小程序：登录态池、wss
```

## 配置驱动：definitions 是核心资产

协议升级只改 YAML，代码不动。

```yaml
# frames.yaml —— 帧结构
frame:
  magic: "5a4d"
  length: {offset: 2, size: 2, endian: le, includes_header: true}
  cmd:    {offset: 4, size: 2, endian: le}
  seq:    {offset: 6, size: 2, endian: le}
  payload: {offset: 8}
```

```yaml
# opcodes.yaml —— 消息号语义
0x1001: {name: login_req,   dir: c2s, desc: 登录请求}
0x1002: {name: login_rsp,   dir: s2c, desc: 登录响应}
0x1003: {name: move_req,    dir: c2s}
0x1004: {name: state_sync,  dir: s2c, desc: 全量状态同步}
```

```yaml
# fields.yaml —— 载荷字段映射
state_sync:
  0x00: {name: server_time, type: u32, desc: Unix 秒}
  0x04: {name: self_x,      type: i16}
  0x06: {name: self_y,      type: i16}
  0x08: {name: hp,          type: u16}
  0x0a: {name: level,       type: u8}
```

```yaml
# codec.yaml —— 加密
codec:
  mode: none          # none | aes_ecb | aes_cbc | xxtea | xor | custom
  key_source: handshake   # handshake | hardcoded | derived
  key_field: 0x20
```

## M4 验收门

- 能自动完成一条完整任务链（例：接任务 → 走到 NPC → 交付）
- 断线能自动重连并恢复在线
- 所有发包间隔符合节流器约束
- 关键决策有日志可回溯
