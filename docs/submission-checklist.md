# 提交前检查清单

> 状态截至 2026-12-04。赛事截止：2027-02-12。

## 资格与报名

- [x] 工具生态赛道
- [x] 公开 GitHub 仓库：https://github.com/pwdh2026/boardsentinel
- [ ] 报名立项审核通过（当前“审核中”）
- [x] 赛事期间新立项、连续 commit（不临近截止一次性上传）
- [ ] 项目演示视频（硬性要求，待用户录制）
- [?] 统一参赛话题：官网写 `#嘉立创EDA AI生态热身赛`，灵感库写 `#嘉立创EDA CLI API AI硬件开发工具生态热身赛`；提交前向主办方确认或视频简介同时保留两者

## 作品硬性要求

- [x] GitHub 公开仓库
- [x] 中文 README
- [x] 目标验收表（`docs/acceptance.md`）
- [x] ≥3 个可运行测试案例（实际 4 个，`cases/run_cases.py`）
- [x] 至少 3 个可运行测试案例、可复现命令
- [x] 真实、连续的开发记录
- [ ] 演示视频在评审期间可访问

## 功能与证据

- [x] `.eprj3` 解析（DOCHEAD/ticket/删除）
- [x] 原理图网表 ↔ PCB 焊盘网 ↔ BOM 级核验
- [x] 语义 diff（拆分/合并/重命名/换型/焊盘漂移）
- [x] 交付包结构核验（Gerber/drill/BOM/CPL）
- [x] 信任分级 + 策略 + 别名/例外
- [x] `--base-ref` 自动基线
- [x] CLI / GitHub Action / SARIF / HTML / MCP
- [x] Action 自测（clean + blocked 路径）
- [x] Ubuntu + Windows CI
- [x] DeepSeek `deepseek-flash` 解释层验证记录
- [x] 真实开源工程验证（50/50 命名网络与官方 netlist 一致）
- [x] v0.1.0 Release

## 提交前最后 30 分钟

- [ ] `python -m pytest` 全绿
- [ ] `python cases/run_cases.py` 4/4
- [ ] GitHub Actions 最新 run 全绿
- [ ] README/视频简介保留统一话题
- [ ] 仓库/视频在评审期可访问（不要删仓库、不要设私密视频）
- [ ] 确认没有 `.env`、API Key、个人隐私文件入库
- [ ] 填写赛事提交表单：仓库链接 + 视频链接

## 已知风险 / 不夸大

- 模型兼容性只实测 DeepSeek 1 家（工具生态赛道不强制接模型，加分有限）。
- 交付包是结构核验，不是完整 CAM 几何检查（不做铜层连通性/边缘间距/环宽）。
- 总线、短接符号、层次端口未完全展开，报告会输出 `UNSUPPORTED_SEMANTIC`。
- 真实工程中的 D1 极性/编号约定需要人工复核（闸门会拦截，配置例外后可放行）。