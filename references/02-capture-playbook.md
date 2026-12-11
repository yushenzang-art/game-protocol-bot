# 02 采集手册（M1）

## 采集纪律（违反任一条就重抓）

1. 从**客户端进程启动之前**开始抓
2. **不加过滤**，先全量录，之后本地筛
3. 同步记录**操作时间轴**：几点几分点了什么
4. 有条件就**录屏**
5. 抓完立刻**冷备份**，后续分析全部在副本上做

目标产物：一次完整 `启动 → 登录 → 进大厅 → 一个最小动作 → 退出` 的会话。

## 一、浏览器 / H5 页游

```
F12 → Network → WS → 点开会话看 Messages（原始帧）
Wireshark 兜底：dumpcap -i INTERFACE -w raw.pcap
代理落盘：mitmdump -p 8080 --set block_global=false -w raw.flow
```

JS 混淆时找 source map：F12 → Sources → 搜 `.map`，命中即等于拿到可读源码。

## 二、微信小程序（含小游戏）

**拿包**：
- PC 微信：`%APPDATA%\Tencent\WeChat\` 或 `...\xwechat_files\` 下的 `*.wxapkg`
- 安卓 root：`/data/data/com.tencent.mm/MicroMsg/<hash>/appbrand/pkg/*.wxapkg`

**解包**：`wxappUnpacker` / `wxapkg` 一类工具，解出 `game.js`、分包、`subpackage`、配置 `app-config.json`。

**抓流量**：
- PC 微信走系统代理，`wss://` 直接进 mitmproxy
- 证书：PC 端装 mitmproxy CA 到系统受信任根
- 小游戏多用 `wss` + JSON 或自定义二进制；先在解包出的 JS 里搜 `WebSocket`、`wx.connectSocket`、`encrypt`、`sign` 定位加解密入口

**登录态（这个平台独有的坎）**：
`wx.login` → code → 服务端换 openid / token。code 一次性、约 5 分钟过期。
脱机端两条路：
1. **登录态池**：真实客户端批量换票，缓存 token，按过期时间轮转
2. **直连换票接口**：拿到换票协议后自己造参数

接口先设计成 `get_session(account) -> token`，手游端另写实现填同一个接口。

## 三、安卓 APK（轻度手游）

**抓 HTTPS / WSS**：
```
mitmdump -p 8080 --set block_global=false -w fixtures/captures/login_001/raw.flow
# 设备侧
adb shell settings put global http_proxy GATEWAY:8080
```

- 安卓 7+ 用户证书不被信任：root 后转系统证书塞 `/system/etc/security/cacerts`，或改 APK 的 `network_security_config`，或上 Magisk 模块
- TLS pinning 命中：改用 Frida 在加密前后 dump 明文

**绕过 pinning 抓明文（首选）**：
```
python r0capture.py -U -f PKG -p fixtures/captures/login_001/traffic.pcap -v
```
原理是 hook `SSL_write` / `SSL_read` 的入参出参，证书层完全不碰。

**证书信任不够时的兜底**：hook OkHttp / HttpURLConnection / conscrypt / boringssl 的 send/recv。

**协议层**：多为 TCP + protobuf。裸 TCP 只能 `dumpcap` 落 pcap，再 tshark 提取载荷：
```
tshark -r raw.pcap -T fields -e data -Y "tcp.payload" > stream.txt
```

**native 签名参数**：jadx 搜 `sign`、`encrypt`、`nativeSign`，落到 `lib*.so` 就上 Frida rpc 直调，别硬逆。

## 四、PC 客户端小网游

- 裸 TCP/UDP：只能 Wireshark，`dumpcap -i INTERFACE -w raw.pcap`
- 有 TLS：抓不到明文就注入客户端进程 hook SSL 层
- QUIC：抓不到就 DNS 黑洞让 QUIC 回落 TCP，或 hook `libquic` / `libcronet`

## 五、采集后立刻做的三件事

1. 原始文件冷备份到独立目录，只读
2. 写 `timeline.jsonl`：`{ts, action, note}`，把操作和帧对起来
3. 跑 `scripts/frame_stats.py` 出第一版统计，确认切帧模型是否成立

## 采集插件

```
mitmdump -s scripts/capture_addon.py --set capture_dir=fixtures/captures/login_001
```

插件落盘格式：
- `events.jsonl` — 每行 `{ts, kind, id, dir, url|method, headers, body_b64}`
- `ws/` — WebSocket 帧按会话分文件
- `timeline.jsonl` — 供人工填操作标注
