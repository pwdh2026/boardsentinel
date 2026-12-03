# 开发日志 01：AI 改板之后，谁来按放行键？

> 立创开源 / oshwhub 开发日志草稿。发布时可按平台格式调整，保留仓库链接与事实数字。

## 为什么做这个

AI 已经能帮忙改原理图、改 PCB 了。但每次改版之后，团队真正害怕的不是“AI 不会改”，而是：

- 原理图把 `LED_A` 拆成了 `LED_A` / `LED_B`，PCB 两个焊盘还挂在旧网络；
- 只改了原理图，忘了同步 PCB 封装；
- BOM 换了器件，PCB 封装没换；
- 发给板厂的 Gerber 是上一版导出的，没人发现。

单板 ERC/DRC 看不出“跨版本回归”；单快照 AI 审图也回答不了“这次改版动了什么、能不能发板”。

## 我们做了什么

**BoardSentinel（改版哨兵）**：给嘉立创EDA `.eprj3` 工程做的发布闸门。

1. 直接解析 `.eprj3` V3 日志（DOCHEAD、ticket 最终一致性），重建原理图引脚网络、PCB 焊盘网络、板框与叠层；
2. 比较两个版本：网络拆分/合并/重命名、器件换型、焊盘漂移、板框/叠层；
3. 交叉核验原理图 ↔ PCB ↔ BOM；
4. 检查交付包结构：Gerber 铜层/板框/钻孔、BOM/CPL 位号与封装；
5. 按 `solid / info / advice` 信任分级，策略决定哪些问题可以拦截；
6. 输出 CLI、JSON、Markdown、SARIF；提供只读 MCP Server 和 GitHub Action。

## 目前的证据

- 官方 skill 生成的 blink 工程：3 个设计案例 + 1 个交付包案例，全部按预期；
- 客户端 4.1.60 可直接打开 `.eprj3`，导出的 Protel2 网表与 BoardSentinel 重建逐引脚一致；
- 真实开源工程 ESP32_S3_Central_Control：50/50 个命名网络与官方 netlist 一致；闸门只留下 2 条与官方 ERC 重合的 D1 问题（其余自动网名/地别名降级为 info）；
- 本机客户端导出的真实 Gerber ZIP/BOM/CPL：结构核验 solid=0；缺 drill、板框不符、BOM 缺位号都会拦截；
- 44 个单测、4 个可运行案例；CI 绿色。

> 这些数字都可以在仓库的 `docs/validation.md`、`cases/` 与 GitHub Actions 日志里复核。

## 与同类工具的区别

- 不是单快照 AI 审图窗口，也不是大而全 EDA 工具箱；
- 只做“改版之后、发板之前”的回归审查与放行；
- 不宣称完整 DRC/ERC，不做 Gerber 铜层连通性重建；
- 自动网名/地别名不轻易拦截；有证据的问题才进入 `fail_on`。

## 下一步

- `--base-ref` 自动检出基线（已加入仓库）；
- 例外/别名策略（进行中）；
- 视觉 diff（基于官方 `easyeda-viewer`）；
- 演示视频（提交前补）。

仓库：https://github.com/pwdh2026/boardsentinel  
参赛话题：`#嘉立创EDA AI生态热身赛`（提交前与官网核对）