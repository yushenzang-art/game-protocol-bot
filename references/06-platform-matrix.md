# 06 双平台差异矩阵（手游 vs 小程序）

## 总原则

一套内核 + 两个适配器。只在三处分叉：**传输 / 登录 / 加密**。决策层、世界模型、状态机完全复用。

## 差异矩阵

| 维度 | 轻度手游（APK） | 微信小程序 / 小游戏 |
|---|---|---|
| 包体获取 | 应用商店/官网直接下 APK | PC 端 `wxapkg`；安卓 root 后 `/data/data/com.tencent.mm/MicroMsg/<hash>/appbrand/pkg/` |
| 代码形态 | dex + `libil2cpp.so` / Cocos `.jsc` | JS 沙箱，`game.js` + 分包 |
| 登录链路 | 账号密码 / SDK token → 服务端票据 | `wx.login` → code → 服务端换 openid；code 一次性、约 5 分钟过期 |
| 传输 | 多为 TCP + protobuf，部分 wss | 多为 `wss://` + JSON 或自定义二进制 |
| 加密 | TLS + 自定义层（`libcms` 类 so） | TLS + JS 层混淆（AES / XXTEA 常见） |
| 采集手法 | mitmproxy + `r0capture` / Frida | PC 微信代理抓 wss；wxapkg 解包直读加密逻辑 |
| 脱机难点 | native 签名参数复现 | 微信登录 code 一次性 + 登录态刷新 |
| 适配器职责 | 证书处理、native 签名、frida 明文 | 登录态池、code 复用策略、wss 连接管理 |

## 小程序登录态设计

```python
# 统一接口，两个实现
class SessionSource(Protocol):
    def get_session(self, account: Account) -> Session: ...

class MobileSessionSource(SessionSource):      # 手游：账号密码/票据
    ...
class MiniProgramSessionSource(SessionSource): # 小程序：登录态池
    ...
```

登录态池要点：
- 缓存 `{token, openid, expires_at}`
- 过期前 60 秒主动刷新
- code 只能用一次，批量换票时串行，失败退避
- 多开时按账号维度隔离，不共享 token

## 小程序解包要点

1. 定位 `*.wxapkg`（PC 端与安卓端路径不同）
2. 解包出 `game.js` / 分包 / `app-config.json`
3. 在 JS 里搜这几个关键字定位入口：
   - `connectSocket` / `WebSocket` — 传输入口
   - `encrypt` / `decrypt` / `sign` — 加密与签名
   - `login` / `code` / `session_key` — 登录
   - `protobuf` / `encode` / `decode` — 序列化
4. 有 source map 就直接拿可读源码

## 手游适配器要点

- APK 拆包：`apktool d` + `jadx`
- Frida 抓明文：`r0capture` hook SSL 层，证书完全不碰
- native 签名参数：Frida `rpc.exports` 直调，比纯静态还原省一周
- 心跳与重连：TCP 断线要区分「网络断」和「服务端踢」，处理路径不同

## 共用内核清单

| 模块 | 手游 | 小程序 |
|---|---|---|
| 帧编解码 | 共用 | 共用 |
| 状态机 | 共用 | 共用 |
| 世界模型 | 共用 | 共用 |
| 决策引擎 | 共用 | 共用 |
| 节流器 | 共用 | 共用 |
| 传输 | tcp / ws | ws / http |
| 登录 | SDK 票据 | 登录态池 |
| 加密 | native 层 | JS 层 |
