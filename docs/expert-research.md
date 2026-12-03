# 顶级项目对标与 BoardSentinel 优化路线

> 调研时间：2026-12-03。Star 数为调研时 GitHub 搜索结果，仅用于判断社区认可度，不代表质量排名。
> 本文只记录可复核的 README / 仓库行为，不把“看起来很强”当结论。

## 1. 调研对象

| 项目 | 生态 | 关键做法 | 对 BoardSentinel 的启示 |
|---|---|---|---|
| [`aklofas/kicad-happy`](https://github.com/aklofas/kicad-happy)（~1.8k★） | KiCad | AI 设计审查 Skill；结构化 pin/net、电源树、子电路、datasheet 交叉核对、EMC/SPICE；**GitHub Action 做 PR 审查**；**fab release gate 检查 Gerber 层齐全、drill 有效**；用 `confidence: datasheet-backed` 区分证据来源 | AI 只做解释/建议，底层必须结构化；CI 原生；交付包检查是“发布门禁”的标配；误报治理是核心竞争力 |
| [`v0id-byte/lceda-pcb-automation`](https://github.com/v0id-byte/lceda-pcb-automation) | LCEDA Pro | CLI 驱动布局自动化；**“plan off-board → pre-check → commit → verify through a different path”**；DRC、原理图==PCB 网表、孤岛/悬空、丝印间距、独立 Gerber/钻孔检查（边缘、孔距、环宽、阻焊坝、锡膏） | 验证必须走“第二条路径”，不能相信 API 的 ok；CAM 检查清单可直接借鉴；我们不做自动布线，但应做交付包结构核验 |
| [`jifengshandian/easyeda-ai-assistant`](https://github.com/jifengshandian/easyeda-ai-assistant)（~99★） | EasyEDA Pro | 原理图对话审查插件；**Pin-Net 绑定置信度 1.0**；13+ 模型厂商；MCP/web search；点击定位元件 | 单快照 AI 审图已很卷；我们的差异必须是“跨版本 + 放行证据”，不是再做一个聊天审图窗口 |
| [`LeonhardtHUST/lceda-connect`](https://github.com/LeonhardtHUST/lceda-connect) | EasyEDA Pro | 大而全的 MCP/CLI 工具箱：CDP、bridge、DRC、板指纹、eprj3 读取/校验/网表、epro2 两版对比、ngspice、MCP 工具集 | 不要比工具数量；我们的定位是“发布闸门”，可与其互补；MCP 的 stdio/工具集分离值得借鉴 |
| [`INTI-CMNB/KiBot`](https://github.com/INTI-CMNB/KiBot) | KiCad | 可脚本/可 CI 的 fab 与文档生成；变体、报告、可复现导出 | CI 原生、可重复导出是硬件团队的刚需；我们的 gate 应输出 CI 可消费的格式（SARIF/JSON/退出码） |
| [`RecurringNoob/FluxLink`](https://github.com/RecurringNoob/FluxLink) | KiCad | **语义 PCB diff**：器件、网络、布线、ERC、电源树、差分对、接地、阻抗、BOM；可视化 viewer；对 git 历史的 RAG 问答 | diff 维度可以更深（BOM/差分对/网络类/叠层）；视觉化对大众评审很有效；自然语言应只做解释层 |
| [`uchan-nos/kicad-diff-visualizer`](https://github.com/uchan-nos/kicad-diff-visualizer)（~66★） | KiCad | 用 `kicad-cli` 为每个 commit 渲染图，服务端展示 PCB/原理图差异（红/蓝/白） | 视觉 diff 的技术路线：渲染两版 → 同坐标叠加/差分；可基于官方 `easyeda-viewer` 实现 |
| [`mixelpixx/KiCAD-MCP-Server`](https://github.com/mixelpixx/KiCAD-MCP-Server)（~3.7k★） | KiCad | 200+ MCP 工具；DRC/ERC、JLCPCB、freerouting、视觉反馈；MCP 2025-06-18 规范 | MCP 工具要标注只读/破坏性；资源/提示词/可视化是 Agent 体验的一部分；但工具广度不是我们的战场 |
| [`easyeda/easyeda-viewer`](https://github.com/easyeda/easyeda-viewer) | EasyEDA Pro | 官方离线单文件 viewer；支持 `.eprj3`/`.epro2`；PNG/SVG 导出；批注数据；无服务端 | 视觉 diff 的最佳底座：官方渲染、无需桌面客户端、可 headless 导出 |
| [`tracespace/tracespace`](https://github.com/tracespace/tracespace)（~956★） | Gerber | Gerber/drill 解析、层识别、SVG 渲染；项目已进入维护停滞 | 层识别与渲染思路可借鉴；不要依赖停滞项目，优先 PyGerber 或自研结构解析 |
| [`easyeda/easyeda-eprj3-skill`](https://github.com/easyeda/easyeda-eprj3-skill) | EasyEDA Pro | 官方 `.eprj3` 生成/编辑/格式校验/ERC/DRC/网表比对 | 我们应消费/互补，不重复；官方格式与样例是 ground truth |
| [`easyeda/easyeda-eprj3-format`](https://github.com/easyeda/easyeda-eprj3-format) | EasyEDA Pro | 官方 V3 格式说明与示例 | 解析器必须以其 schema/示例为准；格式变化要优先适配 |

同类竞品（本赛事内）：

- [`xicunw2027-del/lceda-review-agent`](https://github.com/xicunw2027-del/lceda-review-agent)：单快照 AI 审图 + 一键修复 + CLI 高亮；Agent 赛道。
- [`jifengshandian/easyeda-ai-assistant`](https://github.com/jifengshandian/easyeda-ai-assistant)：原理图对话式审图插件。
- [`v0id-byte/lceda-pcb-automation`](https://github.com/v0id-byte/lceda-pcb-automation)：布局自动化 + 独立 CAM 检查。

结论：**单快照审图与“一键修复”已经拥挤；我们的空格是“跨版本回归 + 可信放行 + 证据链”。**

## 2. 顶级项目的共同模式

1. **确定性模型先行，AI 只做解释层**  
   kicad-happy 用结构化 pin/net/电源树/datasheet 抽取；AI 输出带置信度/证据来源。  
   → BoardSentinel 的 solid/info/advice 与 DeepSeek “explain-only” 方向正确。

2. **用第二条路径验证**  
   lceda-pcb-automation 明确要求：DRC、网表 diff、重新导出几何、Gerber 复检，不能只信 API 返回 ok。  
   → 我们的 gate 还应验证**交付包**，而不仅是工程文件。

3. **CI 原生**  
   kicad-happy 的 GitHub Action、KiBot 的脚本化导出、FluxLink 的 diff viewer。  
   → 我们需要 SARIF、PR 注解、`--base-ref`、稳定退出码与机器可读报告。

4. **误报治理比“能查多少项”更重要**  
   kicad-happy 把回归语料上的误报从 2,271 降到 145；lceda-pcb-automation 把“已知假分裂/悬空”列入豁免。  
   → 我们的自动网名/地别名降级只是开始；还需要**可配置例外 + 回归语料**。

5. **视觉 diff 是大众与专家的共同入口**  
   kicad-diff-visualizer/FluxLink/PCB Diff 都提供渲染叠加或差异图。  
   → 基于官方 `easyeda-viewer` 做 base/head 渲染，是低成本高感知的增强。

6. **官方格式/工具优先**  
   kicad-happy 用 `kicad-cli`，我们用易用官方 `.eprj3` 格式/CLI/viewer；不要逆向猜格式。

7. **只读与写入分离**  
   KiCAD-MCP-Server/lceda-connect 的编辑工具都有副作用；我们的 MCP 坚持 read-only，编辑交给官方/专用 Agent，避免“AI 改坏板”。

## 3. BoardSentinel 当前差距

| 差距 | 现状 | 影响 | 优先级 |
|---|---|---|---|
| 交付包核验 | 只有 `manifest` 哈希绑定，无 Gerber/drill/BOM/CPL 结构核验 | “交付核验”名不副实，和单板审图差异不够 | **P0** |
| CI 原生输出 | 有 Action/退出码/JSON，但无 SARIF/PR 注解 | 采纳成本高，专家评审看不到 GitHub 原生告警 | **P1** |
| 误报治理 | 自动网名/地别名降级；无用户例外/语料库 | 真实工程可能仍有噪音，专家会质疑 | **P1** |
| 格式覆盖 | 总线、短接符号、层次端口未完全展开 | 真实工程覆盖不全，报告 caveat 多 | **P1** |
| diff 深度 | 器件/网络/焊盘/板框/叠层 | 缺 BOM/MPN、差分对/等长、网络类、电源树 | P2 |
| 视觉 diff | 无 | 大众评审感知弱，不如 FluxLink/kicad-diff-visualizer 直观 | P2 |
| MCP 体验 | 3 个只读工具 | 无 resources/prompts/annotations，Agent 体验一般 | P2 |
| 回归/模糊测试 | 23+ 单测、3 案例 | 缺格式损坏/随机输入/大工程回归 | P1 |

## 4. 建议路线图

### P0：交付包结构核验（已落地 v0.1）

目标：让 `gate` 真正覆盖“发板前”的最后一段。当前已实现：

- 新增 `boardsentinel cam`（或 `gate --artifacts <dir>`）：
  - 层齐全：铜层数（来自 stackup）、阻焊/丝印/钻孔/外形文件是否齐全；
  - 板框：Gerber profile 的包围盒 vs `.eprj3` 板框 bbox（容差）；
  - 钻孔：drill 文件存在、孔数/最小孔径与工程 via/pad 孔的基本一致性；
  - BOM/CPL：位号集合、封装/值（若有）与原理图/BOM 的一致性；
  - 证据：交付包文件 SHA-256 + 生成时间 + 工程 commit。
- 解析策略：优先 PyGerber（MIT，2.4.x，可选依赖）；BOM/CPL 用标准库；无依赖时降级为层/文件/位号结构检查。
- 验收：真实 blink Gerber/BOM/CPL 导出作为正例；缺 drill、缺 outline、板框 bbox 不符、BOM 缺位号均有自动化测试。
- 明确不做：不重建铜层连通性、不做全板 DRC；边缘间距/环宽/阻焊坝等几何检查留待 P0.1（可接 PyGerber）。

### P1：CI 原生与误报治理（2 天）

- SARIF 2.1.0 输出（gate）：GitHub code scanning 直接标注；
- Action 增加可选 `upload-sarif`，示例 workflow 加 `security-events: write`；
- `gate --base-ref <git-ref>`：自动 worktree 检出基线，不必手工准备目录；
- `boardsentinel.toml` 增加 `net_aliases` / `known_exceptions`（带 reason/owner），把真实工程的约定（如 D1 极性、PGND 合并）显式化；
- 建立 `corpus/` 回归清单（真实工程、官方示例、合成故障），记录每条规则的误报变化。

### P1：格式覆盖（2 天）

- 短接符号（Short Symbol）：union 两个网络；
- 总线（BUS/BUSENTRY）：至少展开成员网络并在报告标注“已展开/未展开”；
- 层次端口/网络端口：跨页命名合并；
- 为不支持的语义输出 `UNSUPPORTED_SEMANTIC`，而不是静默丢失。

### P2：视觉 diff（2–3 天）

- 用官方 `easyeda-viewer`（单文件、支持 `.eprj3`、PNG/SVG headless 导出）渲染 base/head 的原理图/PCB；
- 输出 HTML：并排 + 叠加 + 高亮变更网络/器件；
- 保留 viewer 官方渲染，避免自研渲染器。
- 风险：Node/Chromium 依赖；作为可选命令，不进核心 gate。

### P2：diff 深度（2 天）

- BOM/MPN/供应商/生命周期变化；
- PCB `NET` 记录中的 `differentialName`/`equalLengthGroupName` diff；
- 网络类/电源树（启发式，标注 confidence）；
- 叠层/阻抗字段变化（已有 stackup diff 基础）。

### P3：MCP 体验与安全（1–2 天）

- MCP 工具加 `readOnlyHint`/`destructiveHint`/`idempotentHint` 注解；
- 增加 resources（最新 gate 报告、项目 manifest）与 prompts（review PR）；
- 解析器 fuzz/损坏输入测试；路径/符号链接约束。

## 5. 不建议做

- **不做第二个单快照 AI 审图窗口**：kicad-happy、easyeda-ai-assistant、lceda-review-agent 已经很强，我们正面撞车没有优势。
- **不做大而全的 EDA 工具箱**：lceda-connect 已经覆盖 CDP/bridge/仿真/格式/两版对比；我们只做发布闸门。
- **不宣称完整 DRC/ERC 或 Gerber 铜层连通性**：这是专家最容易识破的过度承诺。
- **不做无护栏的一键修复**：编辑要留给有事务/回滚能力的 Agent；我们的 MCP 坚持只读。

## 6. 结论

顶级项目的共同点是：**结构化事实、第二条验证路径、CI 原生、低误报、可视化**。

BoardSentinel 的方向是对的，但当前最该补的是 **交付包结构核验**——否则“release gate”只覆盖了设计文件，没有覆盖真正发给板厂的那一包文件。  
建议下一步先做 P0，再做 P1 的 SARIF/例外策略；这两项完成后，作品从“一个很酷的 diff 工具”变成“硬件团队敢接进 CI 的发布闸门”。