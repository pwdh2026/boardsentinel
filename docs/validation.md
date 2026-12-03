# 真实工程验证记录

> 本页只记录可复现的实验与命令输出，不引用截图外的数字。

## 环境

| 项目 | 版本 / 位置 |
|---|---|
| BoardSentinel | 0.1.0，本仓库当前 commit |
| Python | 3.13.6（Windows x64） |
| 嘉立创EDA专业版客户端 | 4.1.60.198f38ab，`C:\Program Files\lceda-pro` |
| 官方 `easyeda-eprj3-skill` | 2.2.11（MIT） |
| 真实工程 | [`UnCrash-ORG/esp32_s3_central_control`](https://github.com/UnCrash-ORG/esp32_s3_central_control) · commit `186f13c9d5f207b82246080196cf76a7d36170f8` · `lceda/Robot.eprj3` |

## 1. 客户端能打开生成/改造后的 `.eprj3`

```bash
lceda-pro open --path .../cases/case1-clean/project/blink.eprj3 --headless true
lceda-pro invoke --session <id> --ext-uuid eda \
  --code "const p = await eda.dmt_Project.getCurrentProjectInfo(); return p;"
```

结果：客户端返回 `blink` 工程，`Schematic1/P1` 与 `PCB1` 均存在。客户端导出的 Protel2 网表：

```text
CTRL   J1-1 R1-1
GND    J1-2 D1-2
LED_A  R1-2 D1-1
```

与 BoardSentinel 重建的逐引脚网表一致。

## 2. 三个案例的官方校验

```bash
node scripts/validate.js --dir cases/case1-clean/project   # OK (0 errors)
node scripts/validate.js --dir cases/case2-net-split/head  # OK (0 errors)
node scripts/validate.js --dir cases/case3-padnet-drift/head # OK (0 errors)
node scripts/erc.js --dir cases/case2-net-split/head       # E002 + E006，按预期失败
node scripts/erc.js --dir cases/case3-padnet-drift/head    # E006，按预期失败
```

说明：故障案例本身是“坏设计”，格式合法但电气不一致；官方 ERC 与 BoardSentinel 指向同一处不一致。

## 3. 真实开源工程

### 3.1 规模

```bash
python -m boardsentinel check .../real-esp32/lceda
```

| 指标 | 数值 |
|---|---|
| 原理图唯一位号 | 80（多 part 单元合并） |
| 原理图网络 | 61 |
| PCB 器件 | 80 |
| PCB 焊盘网络 | 282 |
| 检查耗时 | ≈0.77 s（Windows x64，Python 3.13） |

### 3.2 网表与官方 skill 的对比

```bash
node scripts/netlist.js --dir .../real-esp32/lceda
```

- 官方输出：Main 54 nets / Power 15 nets；合并后 61 个网络（50 个命名网络 + 11 个自动网络）。
- BoardSentinel：61 个网络。
- **50/50 个命名网络的引脚集合与官方完全一致**；自动网络（`N$…` / `$1N…` / `$2N…`）因命名不稳定，不作名称级对比。

### 3.3 闸门结果

```bash
python -m boardsentinel gate .../real-esp32/lceda
# exit 1
```

| 类别 | 数量 | 例子 |
|---|---|---|
| solid（阻断） | 2 | `D1.1: schematic GND != PCB BAT`；`D1.2: schematic BAT != PCB GND` |
| info（只报告） | 124 | 地别名（PGND/DGND vs GND）、自动网名差异、无条件恢复的引脚 |

官方 `erc.js` 对同一工程报 **101 errors**，其中包括：

- 同一处 D1.1 / D1.2 的焊盘网络互换；
- 大量自动网名差异（`N$…` vs `$1N…` / `$2N…`）和地别名差异。

BoardSentinel 的处理：

- D1 的两处差异保留为 solid——**两个独立工具都指向同一处**，需要人工复核；
- 自动网名与地别名降级为 info——它们是导入/命名约定差异，无法证明是真实断路，不应拦截发布。

这就是“信噪比”差异：官方 ERC 的 101 条里，真正需要人看的阻断项只有 D1 两处；BoardSentinel 把它单独留下。

## 4. 仍然无法验证的部分（如实报告）

- `C1`、`C11`、`C9`、`SCREW…` 等在原理图中未恢复出任何引脚网络，工具报 `COMPONENT_NETLIST_EMPTY` info，不参与 PCB 对比；
- 部分引脚（如 `C7.2`、`U2.35`）在原理图中未连接到可恢复的命名导线，报 `UNCONNECTED_PIN` / `PCB_PAD_NET_WITHOUT_SCH_NET` info；
- 不运行完整 DRC/ERC，不反推 Gerber 铜层连通性。

这些限制被写进报告末尾，而不是伪装成“通过”。

## 5. 交付包结构核验（2026-12-03）

用客户端导出的真实 blink 制造文件（`tests/fixtures/blink-exports/`：Gerber ZIP 13 文件、UTF‑16 BOM/CPL）：

```bash
python -m boardsentinel cam cases/case1-clean/project   --artifacts tests/fixtures/blink-exports
```

结果：

| 项目 | 结果 |
|---|---|
| 铜层 | 2/2（TOP/BOTTOM） |
| 板框 bbox | 11.176 × 7.620 mm，与工程一致 |
| 钻孔 | 2 个 .DRL 文件；最小孔径 0.305 mm，与最小 via 孔一致 |
| BOM/CPL | J1/R1/D1 位号一致 |
| solid | 0 |
| info | 2（钻孔数 4 vs via 数 2；最小孔径匹配） |

负例（自动化测试覆盖）：删除 drill → `CAM_DRILL_MISSING`；删除 outline → `CAM_OUTLINE_MISSING`；板框改为 10×5 mm → `CAM_OUTLINE_MISMATCH`；BOM 删除 D1 → `CAM_BOM_MISSING`。

限制：只做结构核验，不做铜层连通性/边缘间距/环宽/阻焊坝几何检查。

## 6. 真实工程语义 diff（2026-12-04）

以同一 ESP32_S3_Central_Control 工程为基线，复制一份 head 并把 `R1.2` 的焊盘网络从 `GND` 改为 `CTRL`：

```bash
python -m boardsentinel diff real-esp32/lceda real-esp32-head
python -m boardsentinel gate real-esp32-head --base real-esp32/lceda
```

结果：

- diff：`pads=1`、`high_risk=1`，输出 `R1.2 PAD_NET_CHANGED GND -> CTRL`；耗时约 1.6 s；
- gate：BLOCK，3 条 solid = 原有 D1 两条 + 新增 `R1.2: schematic GND != PCB CTRL`，info=125；
- head 是临时副本，不进入仓库。

## 7. 复现命令

```bash
git clone --depth 1 https://github.com/UnCrash-ORG/esp32_s3_central_control.git
git clone --depth 1 https://github.com/easyeda/easyeda-eprj3-skill.git
python -m boardsentinel check .../esp32_s3_central_control/lceda
node easyeda-eprj3-skill/scripts/netlist.js --dir .../esp32_s3_central_control/lceda
node easyeda-eprj3-skill/scripts/erc.js --dir .../esp32_s3_central_control/lceda
```