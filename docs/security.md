# 安全边界

BoardSentinel 的默认姿态是**只读审查**。本页说明它信任什么、不信任什么，以及已知的输入限制。

## 读取与写入

- 解析器只读取 `.eprj3` 工程与交付包；不会修改工程、不会自动修复、不会执行工程中的代码。
- CLI 只在你显式指定的路径写报告（Markdown/JSON/HTML/SARIF/manifest）。
- MCP Server 只暴露 `check / cam / diff / gate` 四个只读工具，并在 schema 中标注 `readOnlyHint`；没有写工具。
- `--base-ref` 使用临时 git worktree，gate 结束后在 `finally` 中清理。

## 输入处理

- `.esch2/.epcb2` 逐行解析；无法解析的行进入 warnings，不会静默丢数据或崩溃。
- 交付包 ZIP：
  - 忽略绝对路径与包含 `..` 的条目（防路径穿越）；
  - 最多读取 5,000 个条目、200 MB 未压缩总量；
  - 目录输入跳过符号链接；
  - 坏 ZIP / 读失败只产生 warning。
- Gerber/Excellon 解析是**结构化子集**：坐标、孔径、闪盘、孔数、最小孔径、bbox；不是完整 CAM 几何引擎。

## 模型与密钥

- `tools/deepseek_review.py` 只读取 `DEEPSEEK_API_KEY` 环境变量；密钥不写入记录、仓库或标准输出。
- 模型只解释确定性结果；`explain.py` 的 system prompt 禁止新增/改写 finding，并在 `check_response` 中检查阻断代码与“误报放行”措辞。
- 仓库 `.gitignore` 忽略 `.env`、`*.key`、`secrets/`。

## GitHub Action

- 只读 `contents`；SARIF 上传需要 `security-events: write`，上传步骤 `continue-on-error`，不会淹没 gate 的退出码。
- `base-ref` 通过临时 worktree 检出；结束后删除。
- 报告/HTML/SARIF 作为 artifact 上传；不推送任何分支或评论（评论示例是可选 workflow）。

## 不承诺的部分

- 不是沙箱：对恶意超大文件、极端 Gerber 语法不做资源隔离；不要在不受信任的机器上对未知来源文件做压力测试。
- 不做铜层连通性、边缘间距、环宽、阻焊坝等完整 CAM 几何检查。
- 不替代完整 ERC/DRC。
