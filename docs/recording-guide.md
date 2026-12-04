# 演示视频执行单（3 分钟）

> 目标：让评委看到“真实操作 + 运行结果 + 异常处理”，不需要露脸或专业剪辑。
> 先读 [demo.md](demo.md) 的旁白；本页只讲怎么录。

## 0. 先准备

- 打开 `C:\工作区\我的PCB板\boardsentinel`，确认 `python -m boardsentinel --version` 能跑。
- 关闭微信、含密钥/隐私的窗口；终端字体 18–20pt，深色主题，窗口宽约 100 列。
- 先完整彩排一遍。正式录 2–3 遍。
- 标题卡：`docs/assets/title-card.png`；结尾卡：`docs/assets/end-card.png`（都是 1920×1080）。

## 1. 一条命令启动演示（推荐）

在 PowerShell 里执行：

```powershell
cd "C:\工作区\我的PCB板\boardsentinel"
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\run_demo.ps1
```

脚本会按顺序显示命令、执行、打印 `exit=...`，每步停一下等你按 Enter；中途会打开 HTML 报告和 GitHub Actions。你只需要：

1. 先打开标题卡 PNG，全屏；
2. 开始录屏，停 5 秒；
3. 切到 PowerShell，运行上面的脚本；
4. 每步按 Enter，让输出完整显示；
5. 打开 HTML 报告时，滚动展示阻断项；
6. 最后打开 GitHub Actions/Release，展示绿色状态；
7. 切到结尾卡 PNG，停 3 秒，停止录制。

## 2. 手动命令（不想用脚本时）

```powershell
cd "C:\工作区\我的PCB板\boardsentinel"

python -m boardsentinel --version

python -m boardsentinel gate cases/case1-clean/project --html demo-clean.html

python -m boardsentinel diff cases/case2-net-split/base cases/case2-net-split/head

python -m boardsentinel gate cases/case2-net-split/head --base cases/case2-net-split/base --html demo-block.html
$LASTEXITCODE      # 期望 1

Start-Process demo-block.html

python -m boardsentinel gate cases/case1-clean/project --artifacts tests/fixtures/blink-exports

python -m boardsentinel gate cases/case1-clean/project --artifacts cases/case4-cam-missing-drill/exports
$LASTEXITCODE      # 期望 1
```

预期关键输出：

| 命令 | 预期 |
|---|---|
| `version` | `boardsentinel 0.1.1` |
| 干净工程 gate | `PASS`，solid=0 |
| 语义 diff | `NET_SPLIT`，`high_risk=1` |
| 拆分工程 gate | `BLOCK`，`PIN_NET_MISMATCH` + `NET_SPLIT`，exit 1 |
| CAM 干净包 | `PASS`，solid=0 |
| 缺钻孔包 | `BLOCK`，`CAM_DRILL_MISSING`，exit 1 |

## 3. 录屏工具（任选）

1. **Windows 11 截图工具**：`Win + Shift + S` → 选“录制” → 框选屏幕 → 开始/停止；保存 MP4。最省事。
2. **Xbox Game Bar**：`Win + G` → Capture → 开始录制；适合录单个窗口，可开麦克风。
3. **OBS Studio**（推荐）：窗口采集 + 麦克风，1920×1080 / 30fps，输出 MP4。适合想把终端和浏览器切换录干净。

声音可选：没有麦克风就录无声视频，用 Clipchamp 加字幕；比赛不要求露脸或专业剪辑。

## 4. 剪辑（可选）

- Windows 自带 **Clipchamp**：新建视频 → 导入录屏、标题卡、结尾卡 → 剪掉停顿 → 加字幕 → 导出 1080p MP4。
- 不需要花哨转场；保留真实命令和输出，不要剪成“看起来通过”。

## 5. 发布

- B 站：创作中心 → 投稿 → 上传 MP4。
- 标题：`BoardSentinel 改版哨兵｜嘉立创EDA AI 硬件开发工具生态热身赛`
- 简介：仓库链接 + 4 个案例 + 技术栈 + 两个参赛话题（官网与灵感库文案不一致，建议都带）：
  `#嘉立创EDA AI生态热身赛`
  `#嘉立创EDA CLI API AI硬件开发工具生态热身赛`
- 视频必须公开可访问到评审结束，不要设私密/删除。
- 上传后把链接发给小博，更新 README 和提交清单。

## 6. 避坑

- 不要录到 API Key、微信、个人隐私；终端里不打印密钥。
- 命令在仓库根目录执行；路径用相对路径。
- 拦截命令的退出码 1 要留在画面里。
- 现场失败就暂停重录，不要用旧输出冒充。
- 先跑 `run_demo.ps1` 彩排一遍，确认每一步的 `exit=` 和报告都能出现。