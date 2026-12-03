# MCP 接入

BoardSentinel 内置一个只读的 MCP stdio server，供 Qoder / Claude Code / Codex 等 Agent 直接调用。

```bash
boardsentinel mcp
# 或
python -m boardsentinel mcp
```

## 配置

Qoder / Claude Code（stdio）：

```json
{
  "mcpServers": {
    "boardsentinel": {
      "command": "boardsentinel",
      "args": ["mcp"]
    }
  }
}
```

未安装 console script 时：

```json
{
  "mcpServers": {
    "boardsentinel": {
      "command": "python",
      "args": ["-m", "boardsentinel", "mcp"],
      "cwd": "/path/to/boardsentinel"
    }
  }
}
```

Windows 建议把 `python` 换成完整的解释器路径，或在已激活的虚拟环境中使用。

## 工具

| 工具 | 作用 | 主要参数 |
|---|---|---|
| `boardsentinel_check` | 单快照三方核验（原理图 / PCB / BOM 级） | `project` |
| `boardsentinel_cam` | Gerber/drill/BOM/CPL 结构核验 | `project`, `artifacts`, `bom?`, `cpl?` |
| `boardsentinel_diff` | 两版语义 diff（拆分/合并/重命名/换型/焊盘漂移） | `base`, `head` |
| `boardsentinel_gate` | 发布闸门（审计 + 可选 diff + CAM + 策略） | `project`, `base?`, `config?`, `artifacts?`, `bom?`, `cpl?` |

返回内容为 JSON 文本（`content[0].text`），包含 `summary`、`findings`、`diff`、`passed` 等字段。

## 推荐提示词

```text
请用 boardsentinel_gate 检查 hardware/main-board，
基线是 hardware/main-board@v1.2.0 的 checkout 目录。
如果 passed=false，逐条列出 blocking 项，不要自行判断为通过。
```

```text
请用 boardsentinel_diff 比较这两个 .eprj3 目录，
重点说明哪些网络被拆分/合并，以及哪些焊盘网络发生了变化。
```

## 边界

- 只读：不会修改工程、不会自动修复、不会写文件；
- `gate` 的 `passed` 只代表“按当前策略没有阻断项”，不代表完整 ERC/DRC 通过；
- 自动网名与地别名差异以 info 返回，Agent 不得把它们说成“确认短路”；
- 无法恢复的引脚会在 findings 中如实报告。