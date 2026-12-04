# 公开工单与固件回归案例分析（Desk Research — Plan B 第一支柱）

> **定位声明（严格遵守真实性原则）**：本报告系基于公开技术社区真实工单开展的案头实证研究（Desk Research），用于替代暂缺的一手外部 FAE 访谈样本，验证“固件升级后断连/掉线”排障工作流与证据门槛设计。**全部 15 条主样本与 5 条备选样本均为真实公开工单，可由面试官或审阅者当场点击核验，不含任何虚构案例或伪造一手访谈。**
> - 采集时间：2026-12
> - 数据来源：GitHub Issues（ESP-IDF / Zigbee2MQTT / OpenWrt / Tasmota / arduino-esp32）+ Ubiquiti Community（从 86 条检索候选中深挖 18 条，最终精选 15 条主样本 + 5 条附录备选）
> - 结构化配套数据表：[public-issues.csv](./public-issues.csv)

---

## 0. 一句话结论（按结案归属严格三分：`7 + 5 + 3 = 15`）

在这 15 条“固件/软件升级后断连或失联”的真实报障里（统计归属列与 `public-issues.csv` 的 `bucket` 列严格一一对应，可逐行核对）：

- **`官方已定性` — 7 条（47%）**：拿到官方/维护者侧明确结论或可复现方案。其中 **5 条**有公开修复 commit、发版修复或 OTA 包撤回（`#1`、`#2`、`#6`、`#8`、`#10`），另 **2 条**完成协议互操作/系统级后台机制定位并给出确定性开关缓解（`#3` 关闭 AMPDU、`#15` 关闭网关自带电台 RRM 扫描）；
- **`非被测固件缺陷` — 5 条（33%，整整 1/3）**：最终被判定**不是被测设备固件代码缺陷**——分别是网内混入第三方改装固件设备（`#7`）、5GHz DFS 雷达法规避让（`#11`）、802.11r 快速漫游配置冲突（`#12`）、上游路由器 ARP 表老化（`#13`）、SDK 升级带来的调用方 API 语义变更（`#14`）；
- **`未定性` — 3 条（20%）**：至今悬而未决或无官方定论（`#4`、`#5`、`#9`），典型原因是**缺最小可复现条件、缺测试方法对齐，或厂商未就行为变更给出说明与回滚路径**。

这个 `7 : 5 : 3` 的实证比例本身就是支撑 ProofDesk 产品设计的最强论据：**“升级后断连”报障里整整三分之一最终不是固件 bug；而真正能定性并推动研发修复或撤回的案例，全部具备“版本对齐 + 现象量化 + A/B 对照 + 第三方复核”四维证据链。**

---

## 1. 明细：15 条精选公开工单

字段口径说明：
- **统计归属**（严格三枚举，与第 0 节 `7 / 5 / 3` 完全对齐）：`官方已定性`（7 条） / `非被测固件缺陷`（5 条） / `未定性`（3 条）
- **细分机制**（保留具体物理/工程成因）：反映该工单在协议栈、配置或供应链侧的具体归因

### A. ESP-IDF（设备侧，Wi-Fi 断连的主战场）

| # | 工单 | 设备 / 版本 | 现象 | 最终结论 | 统计归属 | 细分机制 |
|---|---|---|---|---|---|---|
| 1 | [esp-idf#7286](https://github.com/espressif/esp-idf/issues/7286) `WiFi intermittently disconnects due to MIC failure; takes up to a minute to reconnect` | ESP32-PICO-D4，IDF v4.3，AP 为 Apple Airport A1408，同固件 4–5 台设备 | 间歇性 MIC 失败断连，**最长要 1 分钟才重连**；72 条讨论，2021-07 开到 2025-02 才 close | 维护者确认为固件侧缺陷，公开 commit `0960aa8` 关联修复，标记 `Resolution: Done` | `官方已定性` | 固件缺陷修复（有 commit） |
| 2 | [esp-idf#6920](https://github.com/espressif/esp-idf/issues/6920) `Wifi disconnects and is unable to reconnect with WIFI_REASON_MIC_FAILURE code` | ESP32-WROVER-E，IDF v4.2 | 运行 **约 75 小时后** 以 reason=14（MIC_FAILURE）断连，且**之后再也连不上** | 2025-02-25 维护者给出修复 commit `faf4fd2`；2025-04 关闭 | `官方已定性` | 固件缺陷修复（有 commit） |
| 3 | [esp-idf#6375](https://github.com/espressif/esp-idf/issues/6375) `Wifi connection got worse after switching from v4.0.1 to v4.0.2` | ESP32-WROOM-32 自研板，v4.0.1 → v4.0.2 | 只改 IDF 版本，连接质量明显变差；用户第一反应就是“新版本有 bug” | 官方定位：新版本与**对端路由器 AMPDU 策略**互操作导致少量包阻塞在 wifi 层；给出确定性缓解——menuconfig 关闭 Wi-Fi AMPDU TX/RX | `官方已定性` | 协议互操作（官方定性+开关缓解） |
| 4 | [esp-idf#18371](https://github.com/espressif/esp-idf/issues/18371) `WIFI disconnect/slow`（open） | ESP32 / ESP32-S3，v6.1-dev，用户称**从 5.5 开始**出现 | 关联困难、ping 出现 400–750ms 抖动与 timeout；**用接地铜箔/手指遮住天线后一切恢复正常** | 用户自建假设：RX 门限过敏感，TX 时一直判“信道忙”→ CSMA 无限退避，队列堵死。官方尚未定性 | `未定性` | 射频单人假设（open） |
| 5 | [esp-idf#14797](https://github.com/espressif/esp-idf/issues/14797) `v5.3 of ESP-IDF reports notably lower RSSI than v5.1` | ESP32-PICO-V3，v5.3.1 vs v5.1.4 | 同板同环境，v5.3 上报的 RSSI 明显低于 v5.1 | 官方内部用 STA/softAP 例程**未复现**，指出两个版本 PHY 库 RSSI 相关代码无改动；要求补充测试方法无果后关闭 | `未定性` | 缺复现与测试方法对齐 |

### B. Zigbee2MQTT（网关侧升级 / 设备 OTA 固件）

| # | 工单 | 设备 / 版本 | 现象 | 最终结论 | 统计归属 | 细分机制 |
|---|---|---|---|---|---|---|
| 6 | [zigbee2mqtt#25464](https://github.com/Koenkk/zigbee2mqtt/issues/25464) `Z2M won't start after 2.0.0-1 update with Sonoff ZBDongle-E w/ Ember firmware` | Sonoff ZBDongle-E（Ember 7.4.5.0）+ HA 插件 2.0.0-1 | 升级后网关**直接起不来**（卡在 Opening SerialPort），全网设备失联；109 条讨论 | 作者当天给出 hassio 侧修复 commit，数小时后发 2.0.0-2；多人证实切 Edge 后恢复 | `官方已定性` | 网关软件回归（当天发版修复） |
| 7 | [zigbee2mqtt#32523](https://github.com/Koenkk/zigbee2mqtt/issues/32523) `Devices randomly become unavailable after upgrading from 2.11.x to 2.12.1 (ZStack)` | CC2652P（协调器固件 20240710），约 190–200 台设备，90 台路由 | 升级后设备随机 unavailable，`ZCL command failed (Timeout after 10000ms)`，刷新后又活一会儿 | 长期无官方定性，stale 关闭。**后续用户自己结案**：一台刷了第三方固件的 Hobeian 迷你开关入网后才开始污染路由，移除即恢复（见 [tuya-zigbee-switch#501](https://github.com/romasku/tuya-zigbee-switch/issues/501)） | `非被测固件缺陷` | 网内第三方改装设备污染 |
| 8 | [zigbee2mqtt#7941](https://github.com/Koenkk/zigbee2mqtt/issues/7941) `Moes BRT-100-TRV not reporting after OTA update` | Moes BRT-100-TRV 温控阀，OTA 升级后 | 固件升级完成，设备照常联机但**不再上报数据**（假在线） | 维护者直接在 zigbee-OTA 仓库**把该 OTA 包禁用/撤回**（commit `4af6b2a`）—— 教科书式的“问题固件撤回” | `官方已定性` | 缺陷 OTA 包官方撤回 |
| 9 | [zigbee2mqtt#7716](https://github.com/Koenkk/zigbee2mqtt/issues/7716) `After OTA update Ikea E1524/E1810 can't be bound to group - how to downgrade?` | IKEA E1524/E1810 遥控器，OTA 后 | OTA 后组绑定失效；192 条讨论，核心诉求是**“怎么降级”** | 厂商从未说明该变更系有意调整还是缺陷，亦无官方降级路径，社区讨论后无奈关闭 | `未定性` | 厂商静默变更（无官方说明/无回滚） |

### C. OpenWrt（路由器固件升级 → 终端连不上 / 周期掉线）

| # | 工单 | 设备 / 版本 | 现象 | 最终结论 | 统计归属 | 细分机制 |
|---|---|---|---|---|---|---|
| 10 | [openwrt#21486](https://github.com/openwrt/openwrt/issues/21486) `[25.12.0-rc] wifi security: sae-mixed or sae prevents Pixel 10 from connecting` | Cudy WR3000 v1（mediatek/filogic），24.10.5 → 25.12.0-rc2 | 升级后**只有 Pixel 10 连不上**，其它设备正常；把加密改成 `psk2` 就能连 | 收敛到 hostapd `rsn_override` / RSNXE 互操作：mt76 开发者定位并给出 `rsn_override_omit_rsnxe=1` 与 WPA3 兼容修复配置 | `官方已定性` | RC 版本协议栈回归定位 |
| 11 | [openwrt#13731](https://github.com/openwrt/openwrt/issues/13731) `[23.05] WRT3200ACM Wifi disconnects` | Linksys WRT3200ACM，23.05 | 开机 **6–8 小时**后 Wi-Fi 直接“死掉”，需重启 | 社区判定：**DFS 雷达避让**——5GHz 信道检测到雷达信号须按法规停发约 1 小时，非固件 bug；建议信道设 auto 并用 `logread -e RADAR` 验证 | `非被测固件缺陷` | 5GHz DFS 无线电法规避让 |
| 12 | [openwrt#15185](https://github.com/openwrt/openwrt/issues/15185) `Problem disassociated and constantly disconnect Wifi AX3600 802.11R use`（open） | Redmi AX3600（qualcommax），snapshot | 2.4G/5G 反复 deauth：`AP-STA-DISCONNECTED` → `deauthenticated due to inactivity`；智能家居批量反复掉线 | 维护者指向 **802.11r 快速漫游自身配置陷阱**（mobility domain、`dawn` 等组件互相抢踢客户端），需核查用户侧漫游配置 | `非被测固件缺陷` | 用户侧 802.11r 漫游配置冲突 |

### D. Tasmota / arduino-esp32 / Ubiquiti

| # | 工单 | 设备 / 版本 | 现象 | 最终结论 | 统计归属 | 细分机制 |
|---|---|---|---|---|---|---|
| 13 | [Tasmota#10459](https://github.com/arendst/Tasmota/issues/10459) `Wifi disconnects and doesn't know it nor reconnect` | Sonoff 系列 | 网页打不开、看似掉线，但 **MQTT 一直没断** | 重复 issue 关闭。真相：**上游路由器 ARP 表老化**，并非设备掉线；`SetOption41 60`（定时发免费 ARP）可解。判据：MQTT 在线但单播网页不通 | `非被测固件缺陷` | 上游路由器 ARP 老化（极易误判） |
| 14 | [arduino-esp32#3522](https://github.com/espressif/arduino-esp32/issues/3522) `Change of WiFi behavior after recent commit: disconnect(true) seems to permanently close WiFi` | LOLIN32，核心库升级后 | 旧业务代码升级后 `WiFi.scanNetworks()` 报 `wifi not start`，`disconnect(true)` 后 Wi-Fi 关闭 | 属于 **SDK 升级带来的 API 语义收紧**，调用方代码按初始化状态守卫适配即可，非底层固件连接故障 | `非被测固件缺陷` | 调用方未适配新 API 语义 |
| 15 | [Ubiquiti Community：UDR7 每小时 RRM 扫描导致全网 Wi-Fi 掉线](https://community.ui.com/questions/UDR7-built-in-radio-hourly-rrm-scan-disconnects-clients-on-wired-U6-Pro-APs-site-wide-WiFi-drops-at/823d0910-44c5-4ea3-8970-d4834c5ad56c) | UDR7（UniFi OS 6.0.19，另见 5.1.35 / 6.0.17）+ 4× U6 Pro 有线（6.8.2 / 回滚 6.7.35 仍复现） | 每小时同一分钟，**全网 5–25 台客户端同时断**，1–6 分钟后回连；RSSI 正常（-44 ~ -65 dBm），且**触发分钟数随 UniFi OS 升级/重启漂移** | 用 `grep "Trigger rrm scan" /var/log/messages` 把扫描时刻与掉线时刻逐条对齐：UDR7 自带电台每小时触发 RRM/ACS 扫描的 70 秒内必掉。**已确认缓解**：将 UDR7 自带电台设为 Disabled 后扫描行与掉线同步消失 | `官方已定性` | 系统级周期后台任务副作用 |

---

## 2. 五类物理成因拆解（严格互斥：`4 + 3 + 3 + 3 + 2 = 15 条`）

第 0 节按**“工单结案归属（是不是被测固件锅 / 有没有定论）”**分为 `7 / 5 / 3`；若换从 FAE 现场排障视角按**“为什么断（物理与工程成因）”**互斥拆解，15 条样本分布如下：

1. **版本代码回归（真固件/网关软件 bug，最终均有修复 commit 或发版）** — **4 条（27%）**：`#1`、`#2`、`#6`、`#10`
   - 特征：能报出 before/after 确切版本；回滚或切分支可恢复；维护者最终定位到具体代码行并合入修复。
2. **升级引入破坏性行为变更（撤回 / 无回滚路径 / API 语义收紧）** — **3 条（20%）**：`#8`、`#9`、`#14`
   - 特征：系统并非随机崩溃，而是升级后行为逻辑改变。其中 `#8` 由维护者撤回 OTA 包（计入 `官方已定性`），`#14` 需调用方改代码适配新 API（计入 `非被测固件缺陷`），`#9` 因厂商始终未回应且无降级路径而沦为悬案（计入 `未定性`）。
3. **协议互操作 / 默认配置 / 周期后台任务副作用** — **3 条（20%）**：`#3`、`#12`、`#15`
   - 特征：往往与特定对端型号耦合或呈周期性（如整点/固定分钟）发作。其中 `#3`（AMPDU 互操作）与 `#15`（每小时 RRM 扫描）拿到了确定性开关验证（计入 `官方已定性`），`#12` 系用户侧 802.11r 漫游组件冲突（计入 `非被测固件缺陷`）。
4. **纯外部网络环境或无线电法规（与被测固件完全无关）** — **3 条（20%）**：`#7`、`#11`、`#13`
   - 特征：本身占样本 20%；**若与 `#12`（用户漫游配置）和 `#14`（调用方适配）合并，非被测固件缺陷共 5 条，占总样本 33%（1/3）**——所有“升级后断连”报障里最该前置排除的就是这一类。
5. **缺复现条件或测试方法导致悬而未决** — **2 条（13%）**：`#4`、`#5`
   - 特征：缺乏多设备复现或标准测试步骤对齐（若按结案状态合并厂商未回应的 `#9`，共 **3 条（20%）** 处于 `未定性`）。

> **一个反直觉但极有价值的排障细节**：`#15` 里用户先做了四件“直觉上该有效”的动作（调大 GTK 组密钥周期、重置 SSID、升级 Network 应用 `11.0.104 → 11.1.61`、把有线 AP 从 `6.8.2` 回滚到 `6.7.35`）——**全部无效**。真正一锤定音的证据是**“掉线发生的分钟数随网关 UniFi OS 重启/升级时刻漂移”**，这一条时间对齐证据直接把嫌疑从“AP 固件回归”精准改判到“网关自带电台定时扫描”。

---

## 3. 四维核心证据门槛（从 15 条真实工单归纳）

> **排障准则**：任何一条“固件升级后断连”报障，必须先过这 4 道证据关；4 关全过才允许定性为“固件回归缺陷”并升级研发。缺哪一维，下一步补充排查动作也就随之确定。

| 维度 | 核心要求 | 正面样本（证据齐备 → 快速收敛） | 反面样本（证据缺失 → 最终结局） |
|---|---|---|---|
| **D1 版本可对齐** | 同时给出 before / after 确切版本号，且能排除其他拓扑变更混入 | `#10`（`24.10.5 → 25.12.0-rc2`）、`#15`（列出 `6.0.19 / 5.1.35 / 6.0.17`）、`#3`（`v4.0.1 → v4.0.2`） | `#7`（报障称 `2.11.x → 2.12.1` 升级导致，实则同期网内混入了改装固件开关）→ 官方侧长期无解直至 stale 关闭 |
| **D2 现象可量化与时间对齐** | 明确受影响台数、持续时长、RSSI 区间、错误码或日志时间戳，拒绝“经常断/感觉变慢” | `#15`（每小时 5–25 台、持续 1–6 分钟、RSSI `-44~-65 dBm`、`Trigger rrm scan` 日志秒级对齐）、`#2`（运行约 75 小时必现 `reason=14`） | `#4`（仅描述连接脆弱与偶发抖动，缺掉线计数与协议栈事件对齐）→ 至今 `open` |
| **D3 具备 A/B 对照实验** | 回滚即恢复 / 关闭特定功能即恢复 / 交叉通道对比（如 ping vs MQTT vs HTTP）至少具备一项 | `#15`（关 UDR7 电台→掉线立刻消失）、`#3`（关 AMPDU→恢复）、`#13`（MQTT 不断但网页不通→锁定 ARP 老化） | `#5`（仅主观对比 RSSI 偏低，未提供与官方例程一致的对照测试步骤）→ 官方未复现后关闭 |
| **D4 具备独立复核锚点** | 维护者复现确认 / 修复 commit / 补丁发版 / OTA 撤回记录 / 多客户独立同构复现 | `#2`（commit `faf4fd2`）、`#6`（`2.0.0-2` 发版）、`#8`（OTA commit `4af6b2a` 撤回）、`#15`（同帖多用户独立复现） | `#4`（仅作者单套硬件与手指遮挡天线假设，无第三方独立复现）→ 无法进入修复排期 |

**落到一线支持工作流上**：`D1 + D2` 决定**“能不能立案、影响面有多大”**，`D3` 决定**“是不是固件的锅”**，`D4` 决定**“能不能下确认结论并对客户/研发拍板”**。

---

## 4. 可直接引用的量化事实与面试口径（严格遵守“不编造”）

### 4.1 每一条都可指回原工单的事实

- **样本结案三分（`7 / 5 / 3`）**：15 条报障中，**7 条（47%）** 拿到官方定性结论（5 条修复/撤回 + 2 条确定性开关缓解），**5 条（33%）** 最终证实并非被测设备固件缺陷，**3 条（20%）** 因缺复现或厂商无说明至今未定性。
- **故障潜伏时间跨度相差两个数量级**：最快为小时级定时触发（`#15` 每小时固定分钟），最慢需连续运行 **75 小时**才触发一次必死断连（`#2`）——证明“升级后手工点测 10 分钟正常”完全不能替代长周期遥测监控。
- **“假在线 / 假掉线”极易污染统计口径**：`#8` 设备保持联机但停止上报业务数据（假在线）；`#13` MQTT 长连接正常但因路由器 ARP 老化导致局域网网页打不开（假掉线）——必须结合遥测心跳与多维日志去重核验。
- **固件回滚并非无代价按钮**：`#8` 被迫全量撤回 OTA 包，`#9` 累积 192 条讨论核心都在求问“如何降级”却无官方回滚通道——说明固件回滚建议属于典型的高风险决策。

### 4.2 简历与面试表述规范

推荐简历/自我介绍写法（明确自定位为**公开工单实证分析与规则建模者**，绝不冒充现场处理人）：

> 对 ESP-IDF、Zigbee2MQTT、OpenWrt、Ubiquiti 等生态的 **15 条真实公开固件升级断连工单**开展实证归因分析，发现 **33%（5/15）最终并非被测固件缺陷**（如 DFS 法规避让、ARP 老化、漫游配置冲突），归纳出 **D1–D4 四维证据门槛**（版本对齐 / 现象量化 / A/B 对照 / 第三方复核），并将其转化为 ProofDesk 的确定性指标口径、四维 `evidence_coverage` 门禁与高风险动作人工二次确认机制。

面试被追问时的坦诚应答要点：

1. **被问“这是你在公司亲手处理的工单吗？”** → 直接坦诚回答：“不是，这是我在缺少外部企业私有工单条件下做的 Desk Research（Plan B）。全部 15 条都是 GitHub 和 Ubiquiti 社区可公开点开的真实工单，仓库里有完整链接、commit 号和分类 CSV。”
2. **被问“怎么保证分类没有凑数字？”** → 当场展示 `7 / 5 / 3` 的严格判据与第 2 节 `4 + 3 + 3 + 3 + 2 = 15` 的互斥成因表，并主动举 `#13`（ARP 老化）和 `#15`（回滚 AP 无效、实为网关定时 RRM 扫描）两个反直觉案例。

---

## 5. 附录：5 条备选真实工单（供面试追问时补充展开）

| 工单 | 核心排障启示 |
|---|---|
| [esp-idf#10924](https://github.com/espressif/esp-idf/issues/10924) `v4.4.3 → v4.4.4` W5500 初始化导致 Wi-Fi+ETH 全断 | 典型因“缺最小可复现工程”被 `Won't Do` 关闭，反证复现包是升级研发的硬通货 |
| [esp-idf#18634](https://github.com/espressif/esp-idf/issues/18634) `v5.4.2 → v5.4.4` SPP 配对后串口打不开（open） | 维护者直接要求提供 `git bisect` 结果，适合展开讲版本回归二分定位流程 |
| [esp-idf#3898](https://github.com/espressif/esp-idf/issues/3898) OTA 升级后新固件不工作 | 展示 OTA 分区表/引导回滚配置类问题与无线连接故障的边界区分 |
| [openwrt#11650](https://github.com/openwrt/openwrt/issues/11650) DSA 架构下 VLAN+WLAN 漫游出现 300 秒 100% 丢包 | “Wi-Fi 关联成功但业务断流 300 秒”与网桥 FDB 老化周期精准对应，体现通信功底 |
| [zigbee2mqtt#14277](https://github.com/Koenkk/zigbee2mqtt/issues/14277) 升级 `1.28.0` 后仅特定型号传感器状态不更新 | 说明升级故障常局限于单一硬件型号（Model 分桶），不能只看全量混算均值 |

---

## 6. 公开检索复现方法（免密钥可直接验证）

本报告候选池通过 GitHub Search REST API 按“目标仓库 + 升级/断连关键词（`after update` / `upgrade` / `disconnect` / `unavailable` / `OTA`）”拉取 86 条候选工单，按讨论完整度深挖 18 条后人工精筛出上述 15 条主样本。任何审阅者可在 PowerShell 中直接运行以下免 Token 命令复现同类候选检索（遵循 GitHub 未认证接口每分钟 10 次限速）：

```powershell
# 示例：直接向 GitHub Search API 查询 ESP-IDF 中带 disconnect 且讨论数 >= 5 的真实工单
$uri = "https://api.github.com/search/issues?q=repo:espressif/esp-idf+is:issue+disconnect+comments:>=5&per_page=10"
$resp = Invoke-RestMethod -Uri $uri -Headers @{ "User-Agent" = "ProofDesk-DeskResearch" }
$resp.items | Select-Object number, state, comments, title, html_url | Format-Table -AutoSize
```

---

## 7. 对 ProofDesk 产品设计与评测规范的反哺映射（SDD 闭环）

本节将上述 15 条公开工单的实证发现，正式映射回 ProofDesk 的产品假设（见 [product-brief.md](../product-brief.md) 与 [interview-guide.md](../interview-guide.md) 中的 `H1 / H2 / H3`）、系统规范（[spec.md](../../specs/001-support-issue-insight/spec.md)）及 20 条黄金评测集（[golden-set.json](../../evals/golden-set.json)）：

| 实证发现（附工单锚点） | 验证的产品假设 | 驱动/印证的 ProofDesk 具体设计机制 | 对应代码模块与评测门禁 |
|---|---|---|---|
| **故障潜伏期跨度大（1h vs 75h）且存在重复报障、“假在线/假掉线”与单型号聚集**（`#2`、`#8`、`#13`、`#15`、附录 `z2m#14277`） | **验证 H1**（确定性影响统计优于口头估算与全量混算） | 核心指标必须按 `incident_key` 去重并结合 12 周设备遥测由 SQL/Python 确定性计算；按固件版本计算 `firmware_issue_rate` 时强制暴露分母与 `<10 台` 小样本警示（如灰度版 `fw-2.4.1-rc1` 仅 6 台），严禁 LLM 心算指标 | `backend/app/services/metrics.py` (`v1.0.0`)；阻断项 **`B2`**；评测案 `C01`–`C06` |
| **33%（5/15）最终并非被测固件 bug**（DFS `#11`、ARP 老化 `#13`、802.11r `#12`、改装设备 `#7`） | **验证 H2**（未排除环境干扰就盲目提研发必被打回） | Agent 不允许直接输出“确认固件 bug 并自动提研发单”，必须受限于 4 个只读白名单工具，通过 `compare_release_risk` 对齐版本差异，并调用 `suggest_next_checks` 给出环境与配置排查项 | `backend/app/services/agent_tools.py`、`agent_orchestrator.py`；评测案 `C07`–`C10` |
| **缺 D1–D4 证据链必成悬案**（`#4` 缺多机量化、`#5` 缺复现步骤、`#9` 无官方说明） | **验证 H2 & H3**（证据维度残缺时必须诚实拒答/降级） | 将 `D1–D4` 落地为系统四维 `evidence_coverage`（`ticket` 工单、`telemetry` 遥测、`firmware_diff` 固件差异、`kb_article` 知识库/实验室复现）；证据不足时后端强制返回 HTTP `422` 或 `refused_insufficient_evidence`，输出严格拆分为“已确认事实 / 推断假设 / 待补证项” | `backend/app/services/evidence_actions.py`；阻断项 **`B1`、`B3`**；评测案 `C11`–`C16` |
| **OTA 撤回与“无降级路径”代价极高**（`#8` 紧急撤回、`#9` 192 楼求降级无果、`#15` 盲目回滚 AP 无效） | **验证 H3**（高风险动作绝不可由 AI 自动执行） | 固件回滚建议（`recommend_rollback_plan`）与大客户升级通知被锁定为 `high` 风险动作：强制要求人工勾选二次确认（`second_confirmed=true`），所有对外/跨团队文本一律标记 `auto_submitted=false` 仅作草稿，并写入 `audit_logs` | `backend/app/services/evidence_actions.py`；阻断项 **`B4`、`B5`**；评测案 `C17`–`C20` |

### Plan B 验证闭环状态说明

1. **第一支柱（已完成本文件落盘）——行业问题与排障证据链真实性**：通过上述 15 条公开可核验工单完成实证支撑，确认当前 `spec.md` 与 `evals/golden-set.json` 的核心字段与阻断门禁无需推翻重构，完全贴合真实硬件排障逻辑。
2. **第二支柱（待 M7a 部署就绪后执行）——产品交互与防误判可用性实测**：在完成 M7a 线上/本地一键演示环境后，邀请 5–6 位工科背景测试者按固定任务卡完成 15 分钟实操测试（核验能否看懂小样本警示、三分证据表达及二次确认门禁），并将真实耗时与卡点记录至 `docs/research/usability-test.md`。在未获取真实企业 FAE 一手访谈前，所有评测报告与简历表述继续诚实保留边界说明。
