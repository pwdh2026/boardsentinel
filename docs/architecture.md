# 架构与数据流

```text
                    ┌──────────────────────────────┐
                    │  .eprj3 folder project        │
                    │  index / sch/*.esch2 / pcb/*  │
                    └──────────────┬───────────────┘
                                   │
                     ┌─────────────▼─────────────┐
                     │ log.py                    │
                     │ DOCHEAD 分组              │
                     │ (type,id,ticket) 最终一致 │
                     │ 删除记录 / 异常行诊断      │
                     └─────────────┬─────────────┘
                                   │
              ┌────────────────────┴────────────────────┐
              │                                         │
    ┌─────────▼──────────┐                   ┌──────────▼─────────┐
    │ sch.py             │                   │ pcb.py             │
    │ SYMBOL/PIN/ATTR    │                   │ COMPONENT/ATTR     │
    │ 实例变换 + 导线几何 │                   │ PAD_NET/NET/POLY   │
    │ 引脚→网络恢复       │                   │ 焊盘→网络映射       │
    └─────────┬──────────┘                   └──────────┬─────────┘
              └────────────────────┬────────────────────┘
                                   │
                        ┌──────────▼──────────┐
                        │ model.Project       │
                        │ components / nets   │
                        │ pad_nets / outline  │
                        └──────┬───────┬──────┘
                               │       │
                    ┌──────────▼─┐   ┌─▼──────────────┐
                    │ audit.py   │   │ diff.py        │
                    │ 单快照核验  │   │ 两版语义差异    │
                    │ solid/info │   │ split/merge/…  │
                    └──────┬─────┘   └─────┬──────────┘
                           └───────┬───────┘
                                   │
                          ┌────────▼────────┐
                          │ gate.py         │
                          │ 策略 fail_on    │
                          │ solid 才有资格拦 │
                          └────────┬────────┘
                                   │
                    ┌──────────────┴──────────────┐
                    │ report.py                   │
                    │ Markdown / JSON / 证据哈希   │
                    └─────────────────────────────┘
```

## 1. 日志解析

`.esch2/.epcb2` 是逐行 JSON 日志：`{外层}||{内层}|`。

- 外层 `(type, id, ticket)` 用于最终一致性：同一 `(type,id)` 以更高 ticket 为准；`||` 后为空表示删除。
- `DOCHEAD` 划分文档；一个文件可内嵌 SYMBOL / FOOTPRINT / DEVICE / SCH_PAGE（原理图）或 PCB。
- `PAD_NET` 的 id 是复合数组 `["PAD_NET", componentId, padNum, padId]`，因此天然唯一。
- 解析器保留逐行诊断，不猜测；无法解析的行进入 warnings，不会静默丢数据。

## 2. 原理图网表重建

引脚在网络中的归属无法直接从 ATTR 读出来，需要几何：

1. 从 SYMBOL 文档读取 `PIN` 的局部坐标、旋转、长度，以及 `Pin Name/Number` 属性；
2. 按规则变换到图页坐标：绕原点旋转 → 镜像 → 平移；
3. `WIRE` 组携带 `NET` 属性，`LINE.lineGroup` 指向所属组；
4. 引脚端点落在导线线段上（含 T 型接点）即归属该线组的网络；
5. 电源/网络 flag 提供网络名；同一引脚碰到多个不同网络 → `__SHORT__` 诊断；
6. 多页按位号合并，网络按名称全局合并。

这套逻辑在官方生成的 blink 工程上与官方 `netcheck` 一致（6 引脚、3 网络）。

## 3. 交叉核验与信任分级

- **solid**：只放由工程数据确定性推导的判据（引脚网络不等、器件缺失、短路）。
- **info/advice**：可能是有意为之（单端网络、无焊盘引脚、无 Value），默认只报告。
- 闸门策略单独决定“哪条 solid 可以拦”，避免“判据很硬”直接等于“必须停工”。

## 4. 语义 diff

- 器件：新增/删除/换型/换封装/引脚数变化；
- 网络：以“引脚端点集合”为身份，识别
  - split：一个旧网络的端点落到多个新网络；
  - merge：一个 新网络包含多个旧网络的端点；
  - rename：端点集合相同、名称不同；
  - endpoint change：同名但端点变化；
- 焊盘：`(位号, 焊盘号) → 网络` 的逐项变化；
- 板级：板框 POLY、叠层物理记录、层数。

风险分级：split/merge/换型/换封装/层数变化 = high；其余 medium/info。

## 5. 证据与交付

- 每个工程文件的 SHA-256 写入报告；报告与 commit 绑定后可证明放行对象。
- 交付包（Gerber/BOM/CPL）目前只做文件证据绑定，不做铜层连通性反推；这是刻意划出的边界。

## 6. 交付包结构核验（cam）

`cam.py` 不重建铜层连通性，只核验“发板那一包”与工程是否同一版本：

- 输入：Gerber ZIP/目录（自动展开）、可选 BOM/CPL CSV；
- Gerber：按文件名/X2 `%TF.FileFunction` 分类铜层/阻焊/丝印/钢网/外形，统计 bbox/闪盘/走线；
- Drill：Excellon 工具表、孔数、最小孔径；
- 板框：Gerber outline bbox vs `.eprj3` 板框（mil→mm）比较；
- BOM/CPL：自动识别 UTF‑16/UTF‑8 与制表符/逗号，比较位号、封装、值、CPL 面；
- 证据：文件 SHA-256 由 `manifest`/`verify-manifest` 绑定；
- 明确不做：边缘间距、环宽、阻焊坝等几何检查（可用 PyGerber 作为 P0.1 扩展）。

## 7. 基线与策略

- `--base-ref`：`gitref.py` 用临时 worktree 检出 tag/branch/commit，gate 结束后清理；
- `net_aliases`：有意合并的网（如 PGND/DGND→GND）在比较前归一；
- `known exceptions`：按 code/designator/pin/net 匹配，命中后输出 `EXCEPTION_APPLIED`（带 reason/owner），不静默隐藏；
- SARIF/HTML：同一 GateResult 的机器可读与人类可读输出。

## 8. 非目标

- 不做生成器（官方 `easyeda-eprj3-skill` 已覆盖）；
- 不做“一键修复”（修复属于 Agent 赛道，且需要编辑权限与回滚护栏）；
- 不把单快照审图当成改版审查的替代品。