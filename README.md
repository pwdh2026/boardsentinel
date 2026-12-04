# BoardSentinel · 改版哨兵

[![ci](https://github.com/pwdh2026/boardsentinel/actions/workflows/ci.yml/badge.svg)](https://github.com/pwdh2026/boardsentinel/actions/workflows/ci.yml)
[![action-selftest](https://github.com/pwdh2026/boardsentinel/actions/workflows/action-selftest.yml/badge.svg)](https://github.com/pwdh2026/boardsentinel/actions/workflows/action-selftest.yml)
[![repo](https://img.shields.io/badge/GitHub-pwdh2026%2Fboardsentinel-181717)](https://github.com/pwdh2026/boardsentinel)
[![release](https://img.shields.io/github/v/release/pwdh2026/boardsentinel)](https://github.com/pwdh2026/boardsentinel/releases)

**给嘉立创EDA（EasyEDA Pro）`.eprj3` 工程做的硬件改版审查与发布闸门。**

> AI 已经会改板了，但谁敢让 AI 直接发板？
> BoardSentinel 回答的不是“这块板有没有问题”，而是：
> **这次改版动了哪些网络和器件？原理图、PCB、BOM 还对得上吗？能不能放行？**

参赛赛道：嘉立创EDA AI 驱动硬件开发工具生态热身赛 · **工具生态赛道**

参赛话题：`#嘉立创EDA AI生态热身赛`

> 灵感库页面另使用了 `#嘉立创EDA CLI API AI硬件开发工具生态热身赛`；提交前以赛事官网当前页面为准。

---

## 为什么不是又一个“单板审图”

单快照审图工具回答的是“这个工程现在有没有坑”。它无法回答改版最危险的问题：

- 这个 PR 把 `LED_A` 拆成了两个网络，PCB 的两个焊盘还挂在旧网络上；
- 只改了原理图，忘同步 PCB 封装；
- 改了 BOM 器件型号，PCB 封装没换；
- 交付的 Gerber/BOM 是上一版导出的，没人发现。

BoardSentinel 的差异位是 **revision-to-revision**：

1. **语义 diff**：从 `.eprj3` 日志重建规则模型，比较两个版本，识别网络拆分/合并/重命名、器件换型、焊盘网络漂移；
2. **三方交叉核验**：原理图引脚网络 ↔ PCB 焊盘网络 ↔ BOM 级属性；
3. **信任分级闸门**：solid（可否决）/ info / advice 分离，策略文件决定哪些问题能拦住发布；
4. **证据绑定**：报告带上工程文件 SHA-256；`manifest` 可把 Gerber/BOM/CPL 与工程版本绑定，`verify-manifest` 在发板前复核“交付包是不是这一版”；
5. **交付包结构核验**：检查 Gerber 层齐全、板框 bbox、钻孔文件/最小孔径、BOM/CPL 位号与封装/值；缺 drill、板框不符、BOM 缺位号会拦截；
6. **CI 原生**：CLI + GitHub Action + SARIF 2.1.0，PR 上直接给出阻断项与 code scanning 告警。

它不替代 EDA 的 ERC/DRC，也不重复官方 `easyeda-eprj3-skill` 的生成与单板检查；它补的是**版本之间的回归审查**。

---

## 快速开始

要求 Python ≥ 3.11，无运行时第三方依赖。

```bash
python -m pip install -e .
boardsentinel doctor
```

```bash
# 单快照核验
boardsentinel check cases/case1-clean/project --report report.md

# 两版语义 diff
boardsentinel diff cases/case2-net-split/base cases/case2-net-split/head

# 发布闸门（可带基线）
boardsentinel gate cases/case2-net-split/head \
  --base cases/case2-net-split/base \
  --report gate.md

# 交付包证据：把导出的 Gerber/BOM 绑定到当前工程版本
boardsentinel manifest cases/case1-clean/project \
  --artifact exports/gerber.zip --out manifest.json
boardsentinel verify-manifest manifest.json
```

### 四个可运行案例

```bash
python cases/run_cases.py
```

| 案例 | 场景 | 预期 |
|---|---|---|
| `case1-clean` | 官方 skill 生成的干净 blink 工程 | PASS，solid=0 |
| `case2-net-split` | 原理图把 `LED_A` 拆分为 `LED_A`/`LED_B`，PCB 未同步 | BLOCK：`NET_SPLIT` + `PIN_NET_MISMATCH` |
| `case3-padnet-drift` | PCB 上 `R1.2` 焊盘网络从 `LED_A` 漂移到 `CTRL` | BLOCK：`PIN_NET_MISMATCH` |
| `case4-cam-missing-drill` | 同一干净工程，交付 Gerber 包缺钻孔文件 | BLOCK：`CAM_DRILL_MISSING` |

案例基座由官方 MIT 许可的 [`easyeda/easyeda-eprj3-skill`](https://github.com/easyeda/easyeda-eprj3-skill) 从 `blink.json` 生成；变体在快照内改写记录，与 EDA 自身的保存方式一致。

### 真实性与交叉验证

- 本机 **嘉立创EDA专业版 4.1.60** 客户端可直接打开 `case1-clean` 的 `.eprj3`，原理图页与 PCB 均正常加载；
- 客户端导出的 Protel2 网表为：

  ```text
  CTRL   J1-1 R1-1
  GND    J1-2 D1-2
  LED_A  R1-2 D1-1
  ```

  与 BoardSentinel 重建的逐引脚网表完全一致；
- 官方 `easyeda-eprj3-skill` 的 `validate.js` 对三个案例均报 `0 errors`；`erc.js` 对拆分案例报 `E002/E006`、对漂移案例报 `E006`，与 BoardSentinel 的 `NET_SPLIT` / `PIN_NET_MISMATCH` 一一对应。

![blink schematic](docs/assets/blink-schematic.png)

![blink pcb](docs/assets/blink-pcb.png)

### 真实开源工程验证

在 [`UnCrash-ORG/esp32_s3_central_control`](https://github.com/UnCrash-ORG/esp32_s3_central_control)（`lceda/Robot.eprj3`，commit `186f13c`）上实测：

- 80 个位号、61 个网络、282 个焊盘网络；检查耗时约 0.77 s；
- **50/50 个命名网络的引脚集合与官方 `netlist.js` 完全一致**；
- 闸门只留下 **2 条 solid**：`D1.1`/`D1.2` 的焊盘网络互换；
- 官方 `erc.js` 对同一工程报 101 条错误，其中包含同一处 D1；其余大量是自动网名差异（`N$…` vs `$2N…`）与地别名（DGND/PGND vs GND），BoardSentinel 将其降级为 info；
- 另有 124 条“无法验证”的信息项（未恢复的引脚、未命名导线等），如实报告而不拦截。

详细命令、输出与限制见 [`docs/validation.md`](docs/validation.md)。

---

## MCP：让 Agent 调用审查能力

```bash
boardsentinel mcp   # read-only stdio MCP server
```

提供 `boardsentinel_check` / `boardsentinel_diff` / `boardsentinel_gate` 三个工具，只读、不改工程；配置与提示词见 [`docs/mcp.md`](docs/mcp.md)，Agent 侧技能说明见 [`skills/boardsentinel/SKILL.md`](skills/boardsentinel/SKILL.md)。

## 安全边界

只读审查、ZIP 路径穿越/体积限制、MCP 只读注解、模型密钥仅环境变量。详见 [`docs/security.md`](docs/security.md)。

## 开发日志

- [开发日志 01](docs/devlog-01.md)：为什么 AI 改板后需要发布闸门。
- [提交前检查清单](docs/submission-checklist.md) 与 [Changelog](CHANGELOG.md)。
- [演示视频执行单](docs/recording-guide.md) 与标题/结尾卡（`docs/assets/title-card.png`、`end-card.png`）。

## 专家对标

我们调研了 `kicad-happy`、`lceda-pcb-automation`、`KiBot`、`FluxLink`、`kicad-diff-visualizer`、`KiCAD-MCP-Server`、官方 `easyeda-viewer` 等项目的做法。结论：单快照审图已很拥挤，BoardSentinel 的空格是“跨版本回归 + 可信放行 + 证据链”；下一步最该补的是**交付包结构核验**（Gerber/drill/BOM/CPL），再做 CI 原生与视觉 diff。完整对标、差距表与 P0/P1/P2 路线见 [`docs/expert-research.md`](docs/expert-research.md)。

## 模型验证（DeepSeek）

2026-12-04 用 DeepSeek 官方接口（`deepseek-flash`）对四组案例（含 CAM 交付包）做了“只解释、不改判据”的实测：

- 干净案例：PASS；
- 网络拆分案例：BLOCK，模型保留 `NET_SPLIT` 与 `PIN_NET_MISMATCH`；
- 焊盘漂移案例：BLOCK，模型保留 `PIN_NET_MISMATCH`，并把 `PAD_NET_CHANGED` 正确标为 info；
- CAM 缺钻孔案例：BLOCK，模型保留 `CAM_DRILL_MISSING`。

守卫检查全部通过（未出现“可以放行/已通过”等误报措辞）。完整记录（含确定性输入、模型输出与 token 用量）见 [`docs/model-runs/deepseek-flash-2026-12-04.md`](docs/model-runs/deepseek-flash-2026-12-04.md)。密钥仅通过 `DEEPSEEK_API_KEY` 环境变量传入，不入库。

复现：

```bash
DEEPSEEK_API_KEY=... python tools/deepseek_review.py   --suite cases --model deepseek-flash   --out docs/model-runs/deepseek-flash-2026-12-04.md
```

模型只做解释层，不能改变 gate；工具生态赛道不强制接模型。

## GitHub Action

仓库内置 composite action（见 [`action.yml`](action.yml)）：

```yaml
- uses: actions/checkout@v4
  with: { fetch-depth: 0 }
- uses: your-org/boardsentinel@v1
  with:
    project: hardware/main-board
    base-ref: origin/${{ github.base_ref }}
    report: boardsentinel-report.md
    artifacts: exports/    # 可选：Gerber ZIP/目录；同目录可放 BOM/CPL CSV
```

Action 会把基线版本 checkout 到临时 worktree，运行 `boardsentinel gate --base ...`，把 Markdown/HTML 报告写入 step summary/artifact，并生成 `boardsentinel.sarif` 上传到 GitHub code scanning（需要 `security-events: write`；上传失败默认不淹没 gate 结果）。策略在工程根目录的 `boardsentinel.toml` 中配置（示例见 [`boardsentinel.example.toml`](boardsentinel.example.toml)）。

---

## 信任分级与策略

| 级别 | 含义 | 默认是否拦截 |
|---|---|---|
| solid | 由工程数据确定性推导，可复现 | 仅当代码出现在 `fail_on` |
| info | 有用信号，可能是有意为之 | 否 |
| advice | 风格 / 卫生建议 | 否 |

默认拦截：`PIN_NET_MISMATCH`、`COMPONENT_MISSING_IN_PCB`、`COMPONENT_MISSING_IN_SCH`、`PIN_SHORT`、`NET_SPLIT`、`NET_MERGE`，以及带 `--artifacts` 时的 CAM 缺层/缺钻孔/板框不符/BOM 位号缺失。其余只报告。

真实工程可以用 `net_aliases` 声明有意合并的地网络，用 `known exceptions` 记录已核实的约定；例外不会静默消失，报告会输出 `EXCEPTION_APPLIED` 并带上 reason/owner。

设计原则：**会误报的判据不许有否决权。** 策略可以收紧，但每个拦截项都必须能追溯到工程数据。

---

## 输出

`--json` 输出结构化结果，便于 AI Agent / CI 消费；`--report` 输出中文 Markdown，包含：

- 放行结论与阻断项；
- 其余发现（按信任级别）；
- 器件 / 网络 / 焊盘 / 板级差异；
- 工程文件 SHA-256 证据；
- “本工具看不见什么”。

---

## 支持范围与限制

**已支持**

- `.eprj3` 文件夹工程索引与 `sch/*/*.esch2`、`pcb/*.epcb2` 日志；
- DOCHEAD 文档分组、ticket 最终一致性、删除记录；
- 原理图：符号引脚、实例变换、导线 NET 属性、电源/网络 flag、多页合并；
- PCB：器件实例、`PAD_NET`、网络表、板框（layer 11）、叠层物理记录；
- 原理图 ↔ PCB ↔ BOM 级一致性；
- 两版语义 diff（拆分/合并/重命名/端点变化/换型/板框/叠层）；
- 交付包结构核验（Gerber/drill/BOM/CPL）与 SHA-256 证据、策略闸门、JSON/Markdown/HTML 报告、GitHub Action、SARIF；CI 覆盖 Linux 与 Windows。

**明确不做 / 已知限制**

- 不替代完整 ERC/DRC，不判断电气设计“对不对”；
- 不反推 Gerber/钻孔的铜层连通性（交付包只做证据绑定，不做几何重建）；
- 总线（BUS）、短接符号（Short Symbol）、层次端口尚未完全展开，遇到会在诊断中提示；
- `.eprj2` 单文件旧格式不在扫描范围；官方提供格式转换器。

**判断口径**：把“能算出来的”和“该不该拦”分开。BoardSentinel 不会把无法证明的问题说成没问题。

---

## 开发

```bash
python -m pip install -e .[dev]
python -m pytest
python cases/run_cases.py
```

目录：

```
boardsentinel/       解析、模型、核验、diff、闸门、报告、CLI
tests/               单元测试与 blink 基座/变体
cases/               三个可运行评审案例 + run_cases.py
action.yml           GitHub composite action
docs/acceptance.md   目标验收表
docs/architecture.md 架构与数据流
```

## 许可与致谢

MIT License。案例基座由官方 `easyeda/easyeda-eprj3-skill`（MIT）生成；格式依据官方 `easyeda/easyeda-eprj3-format` 与随客户端分发的 V3 格式文档。