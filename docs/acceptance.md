# 目标验收表（v0.1）

对应赛事「作品提交要求」与 BoardSentinel 自身目标。状态以本仓库当前 commit 为准。

## A. 赛事硬性要求

| 编号 | 要求 | 状态 | 证据 |
|---|---|---|---|
| R1 | 赛事期间新立项、GitHub 公开仓库 | ✅ | [pwdh2026/boardsentinel](https://github.com/pwdh2026/boardsentinel)，首个 commit 2026-12-03 |
| R2 | 中文 README | ✅ | `README.md` |
| R3 | 目标验收表 | ✅ | 本文件 |
| R4 | ≥3 个可运行测试案例 | ✅ | `cases/` + `python cases/run_cases.py` |
| R5 | 真实、连续开发记录 | 🚧 进行中 | 持续提交（当前 10+ 个 commit）；按日继续提交，禁止临近截止一次性上传 |
| R6 | 项目演示视频 | 🚧 待录制 | 脚本见 `docs/demo.md` |
| R7 | 统一参赛话题 | ✅ | README 顶部；提交前与官网核对（官网与灵感库文案不一致） |
| R8 | 实质接入 `.eprj3` 工程数据 | ✅ | 直接解析官方格式日志，不使用预设结果 |

## B. 功能验收

| 编号 | 目标 | 验收标准 | 状态 | 证据 |
|---|---|---|---|---|
| G1 | `.eprj3` 日志解析 | DOCHEAD 分组、ticket 最终一致性、删除记录、V3 行格式 | ✅ | `boardsentinel/log.py`；`tests/test_log.py` |
| G2 | 规范模型与网表重建 | 从符号/实例/导线几何重建引脚网络；blink 与官方 `netcheck` 及**客户端导出的 Protel2 网表**逐引脚一致；真实工程 50/50 命名网络与官方 netlist 一致 | ✅ | `boardsentinel/sch.py`；`tests/test_project.py`；`docs/validation.md` |
| G3 | PCB 模型 | 器件、`PAD_NET`、网络表、板框、叠层 | ✅ | `boardsentinel/pcb.py` |
| G4 | 三方交叉核验 | 原理图 ↔ PCB ↔ BOM 级属性；solid 仅来自确定性判据；真实工程仅 2 条 solid，且与官方 ERC 指向同一处 D1 | ✅ | `boardsentinel/audit.py`；`tests/test_audit.py`；`docs/validation.md` |
| G5 | 语义 diff | 网络拆分/合并/重命名/端点变化、器件换型、焊盘漂移、板框/叠层 | ✅ | `boardsentinel/diff.py`；`tests/test_diff.py` |
| G6 | 发布闸门 | 策略控制拦截项；`DIFF_REQUIRED`；退出码 | ✅ | `boardsentinel/gate.py`；`tests/test_gate.py` |
| G7 | 报告与证据 | Markdown/JSON；工程与交付包 SHA-256；`manifest` / `verify-manifest`；局限说明 | ✅ | `boardsentinel/report.py`、`boardsentinel/manifest.py`；`tests/test_manifest.py` |
| G8 | GitHub Action / CI | composite action + PR 示例 + 本仓 CI + SARIF 2.1.0 | ✅ | `action.yml`、`boardsentinel/sarif.py`、`.github/workflows/ci.yml`、`examples/pr-gate.yml` |
| G9 | 四个可运行案例 | 干净放行 / 网络拆分 / 焊盘漂移 / 交付包缺钻孔 | ✅ | `python cases/run_cases.py` |
| G10 | 演示视频 | 3 分钟，展示 PR 审查与拦截 | 🚧 | `docs/demo.md` |
| G11 | MCP / 多模型兼容 | 只读 MCP Server（3 工具）+ Agent Skill；DeepSeek `deepseek-flash` 四案例（含 CAM）实测通过 | ✅ DeepSeek 1 家；多厂商可选 | `boardsentinel/mcp.py`；`docs/model-runs/deepseek-flash-2026-12-04.md` |

| G12 | 顶级项目对标与优化路线 | 调研 10+ 个硬件 CI/diff/MCP 项目并输出差距与 P0/P1/P2 路线 | ✅ | `docs/expert-research.md` |
| G13 | 交付包结构核验（P0） | Gerber 层/板框/钻孔 + BOM/CPL 位号与封装/值；缺 drill、板框不符、BOM 缺位号、证据哈希失效会拦截 | ✅ | `boardsentinel/cam.py`；`tests/test_cam.py`；`tests/fixtures/blink-exports/` |
| G14 | git 基线 + 例外策略 | `--base-ref` 自动 worktree；`net_aliases` / `known exceptions` 带 reason，不静默隐藏 | ✅ | `boardsentinel/gitref.py`；`boardsentinel/gate.py`；`tests/test_gitref.py` |
| G15 | Action 自测 | 本仓 workflow 用 composite action 跑 clean 与 blocked 两条路径 | ✅ | `.github/workflows/action-selftest.yml` |

## C. 验收命令（可直接复现）

```bash
python -m pip install -e ".[dev]"
python -m pytest                     # 14 passed
python cases/run_cases.py            # All 4 cases passed
python -m boardsentinel gate cases/case2-net-split/head \
  --base cases/case2-net-split/base --report /tmp/gate.md   # exit 1
```

## D. 已知限制（不得当成功宣称）

- 不运行完整 ERC/DRC，不判断电气设计正确性；
- 不反推 Gerber/钻孔铜层连通性；
- 总线、短接符号、层次端口尚未完全展开；
- 器件 Value 若未写入 `.eprj3`（官方 builder 即如此），diff 只能看到 device/footprint 变化。

## E. 评审加分位的自我约束

- **不刷无意义指标**：案例均为可复现工程，不伪造“检出率”；
- **不宣称未验证的事**：视频与 README 中的性能/效果数字必须来自本仓库命令输出；
- **误报优先**：会误报的判据不得进入默认 `fail_on`。