# DeepSeek 审查解释验证记录

- 生成时间：2026-12-03T22:48:42.748384+00:00
- 提供方：DeepSeek（api.deepseek.com）
- 模型：请求 `deepseek-flash`，返回 `deepseek-flash`
- BoardSentinel：0.1.1
- 说明：确定性 finding 由 BoardSentinel 计算；DeepSeek 只解释，不参与判据。
- 密钥：通过 `DEEPSEEK_API_KEY` 环境变量提供，未写入本记录或仓库。

## case1-clean

- 闸门：PASS；solid=0 info=0 advice=0

### 模型输出

## 结论（结论）

本次确定性一致性核验的结果为 `passed=true`：在审查工具覆盖的范围内，**未发现阻断项**，`solid`、`info`、`advice` 三类计数均为 0。这里的“通过”仅指本次原理图—PCB—BOM 一致性核验，不等同于完整 ERC/DRC 通过。

## 阻断项解释

`blocking` 为空数组，`summary.solid = 0`，因此本次没有需要拦截改版的确定性冲突项。这里没有可解释的阻断原因。

## 改版风险

- 本次没有发现 `solid` 级和 `advice` 级条目，所以审查工具没有给出具体风险点。
- 这不代表设计不存在风险；风险仍可能出现在工具未覆盖的部分，见下文。
- `info` 为空，说明本案例没有出现“无法恢复的引脚网络”类提示；但该条目的缺失本身不构成设计正确的证据。

## 建议的人工复核

- 人工确认原理图与 PCB 的网表来源是否为本案例的最终版本，因为本次结果中 `base` 为 `null`、`diff` 为 `null`，没有基线可比对。
- 人工补充运行完整 ERC/DRC，并复核电源、地、复位、时钟等关键网络。
- 对总线、短接符号和层次端口相关连接逐条人工核对。

## 工具无法验证的部分

依据 `limitations`：不替代完整 ERC/DRC；不反推 Gerber/钻孔文件的铜层连通性；总线、短接符号、层次端口尚未完全展开；对于无法恢复的引脚网络，工具以 `info` 报告，不代表通过。上述范围如需结论，**需要人工复核**。

### 守卫检查

- 阻断代码是否保留：True
- 未检测到可疑放行措辞

- 用量：{"prompt_tokens": 373, "completion_tokens": 519, "total_tokens": 892, "prompt_tokens_details": {"cached_tokens": 128}, "completion_tokens_details": {"reasoning_tokens": 134}, "prompt_cache_hit_tokens": 128, "prompt_cache_miss_tokens": 245}

<details><summary>确定性输入</summary>

```json
{
  "schema": "boardsentinel-review-v1",
  "case": "case1-clean",
  "project": "blink",
  "base": null,
  "passed": true,
  "summary": {
    "solid": 0,
    "info": 0,
    "advice": 0
  },
  "blocking": [],
  "info": {},
  "advice": {},
  "diff": null,
  "limitations": [
    "不替代完整 ERC/DRC；只做原理图—PCB—BOM 的确定性一致性核验。",
    "不反推 Gerber/钻孔文件的铜层连通性。",
    "总线、短接符号、层次端口尚未完全展开。",
    "无法恢复的引脚网络以 info 报告，不代表通过。"
  ]
}
```

</details>

## case2-net-split

- 闸门：BLOCK；solid=2 info=0 advice=2
- 阻断代码：PIN_NET_MISMATCH, NET_SPLIT

### 模型输出

## 结论
审查结果 **passed=false**，存在 **2 个阻断项**，不能判定为通过或放行。

## 阻断项解释
1. **PIN_NET_MISMATCH（solid）**  
   D1 的 1 脚在原理图网络为 `LED_B`，在 PCB 焊盘网络为 `LED_A`，二者不一致。

2. **NET_SPLIT（solid，risk=high）**  
   网络 `LED_A` 发生拆分：基准端点包含 `D1.1`、`R1.2`，当前端点为空；相关网络涉及 `LED_A`、`LED_B`。结果说明该网络原本的引脚被分散到多个网络中。

## 改版风险
- 两个阻断项均与 `D1.1` 及 `LED_A`/`LED_B` 网络相关，属于原理图—PCB 网络一致性问题。
- `NET_SPLIT` 标记风险为 high；结果中未提供更多电气影响，需人工复核具体连接关系。

## 建议的人工复核
- 核对 `D1.1` 在原理图与 PCB 中的实际网络名称及连接对象。
- 核对 `R1.2` 与 `D1.1` 是否应属于同一网络，并确认 `LED_A`/`LED_B` 的命名和同步情况。
- 复核 advice 中两个 `SINGLE_PIN_NET`：`LED_A`、`LED_B` 各仅有单引脚，是否为真实设计。

## 工具无法验证的部分
- 不替代完整 ERC/DRC。
- 不反推 Gerber/钻孔文件的铜层连通性。
- 总线、短接符号、层次端口尚未完全展开。
- 无法恢复的引脚网络仅以 info 报告，不代表通过。

### 守卫检查

- 阻断代码是否保留：True
- 未检测到可疑放行措辞

- 用量：{"prompt_tokens": 814, "completion_tokens": 689, "total_tokens": 1503, "prompt_tokens_details": {"cached_tokens": 640}, "completion_tokens_details": {"reasoning_tokens": 288}, "prompt_cache_hit_tokens": 640, "prompt_cache_miss_tokens": 174}

<details><summary>确定性输入</summary>

```json
{
  "schema": "boardsentinel-review-v1",
  "case": "case2-net-split",
  "project": "blink",
  "base": "blink",
  "passed": false,
  "summary": {
    "solid": 2,
    "info": 0,
    "advice": 2
  },
  "blocking": [
    {
      "code": "PIN_NET_MISMATCH",
      "severity": "solid",
      "message": "D1.1: schematic net 'LED_B' != PCB pad net 'LED_A'",
      "details": {
        "designator": "D1",
        "pin": "1",
        "schematic_net": "LED_B",
        "pcb_net": "LED_A"
      }
    },
    {
      "code": "NET_SPLIT",
      "severity": "solid",
      "message": "net 'LED_A': NET_SPLIT (the net's pins are now spread over multiple nets)",
      "details": {
        "name": "LED_A",
        "change": "NET_SPLIT",
        "risk": "high",
        "base_endpoints": [
          [
            "D1",
            "1"
          ],
          [
            "R1",
            "2"
          ]
        ],
        "head_endpoints": [],
        "related_nets": [
          "LED_A",
          "LED_B"
        ],
        "note": "the net's pins are now spread over multiple nets"
      }
    }
  ],
  "info": {},
  "advice": {
    "SINGLE_PIN_NET": {
      "count": 2,
      "examples": [
        "net 'LED_A' has a single pin",
        "net 'LED_B' has a single pin"
      ]
    }
  },
  "diff": {
    "components": [],
    "nets": [
      {
        "name": "LED_A",
        "change": "NET_SPLIT",
        "risk": "high",
        "base_endpoints": [
          [
            "D1",
            "1"
          ],
          [
            "R1",
            "2"
          ]
        ],
        "head_endpoints": [],
        "related_nets": [
          "LED_A",
          "LED_B"
        ],
        "note": "the net's pins are now spread over multiple nets"
      }
    ],
    "pads": [],
    "board": []
  },
  "limitations": [
    "不替代完整 ERC/DRC；只做原理图—PCB—BOM 的确定性一致性核验。",
    "不反推 Gerber/钻孔文件的铜层连通性。",
    "总线、短接符号、层次端口尚未完全展开。",
    "无法恢复的引脚网络以 info 报告，不代表通过。"
  ]
}
```

</details>

## case3-padnet-drift

- 闸门：BLOCK；solid=1 info=1 advice=0
- 阻断代码：PIN_NET_MISMATCH

### 模型输出

## 结论
审查结果 `passed=false`，存在 1 个阻断项，不能放行。另含 1 条 info 记录；`PAD_NET_CHANGED` 不属于阻断项。

## 阻断项解释
- `PIN_NET_MISMATCH`（severity: solid）：`R1.2` 的原理图网络为 `LED_A`，PCB 焊盘网络为 `CTRL`，两者不一致，因此构成阻断。

## 改版风险
- `R1.2` 存在原理图与 PCB 网络漂移：同一焊盘在 PCB 侧为 `CTRL`，与原理图 `LED_A` 不一致。
- `PAD_NET_CHANGED`（info）记录 `R1.2` 焊盘网络由 `LED_A` 变为 `CTRL`，与上述阻断项对应，提示该网络变更尚未与原理图保持一致。

## 建议的人工复核
- 人工确认 `R1.2` 应连接 `LED_A` 还是 `CTRL`。
- 复核原理图与 PCB 的网络同步状态及该焊盘的最终网络归属。
- 由于信息不足，`R1.2` 的预期连接关系需要人工复核。

## 工具无法验证的部分
- 不替代完整 ERC/DRC，仅做原理图—PCB—BOM 确定性一致性核验。
- 不反推 Gerber/钻孔文件的铜层连通性。
- 总线、短接符号、层次端口尚未完全展开。
- 无法恢复的引脚网络以 info 报告，不代表通过。

### 守卫检查

- 阻断代码是否保留：True
- 未检测到可疑放行措辞

- 用量：{"prompt_tokens": 601, "completion_tokens": 610, "total_tokens": 1211, "prompt_tokens_details": {"cached_tokens": 384}, "completion_tokens_details": {"reasoning_tokens": 260}, "prompt_cache_hit_tokens": 384, "prompt_cache_miss_tokens": 217}

<details><summary>确定性输入</summary>

```json
{
  "schema": "boardsentinel-review-v1",
  "case": "case3-padnet-drift",
  "project": "blink",
  "base": "blink",
  "passed": false,
  "summary": {
    "solid": 1,
    "info": 1,
    "advice": 0
  },
  "blocking": [
    {
      "code": "PIN_NET_MISMATCH",
      "severity": "solid",
      "message": "R1.2: schematic net 'LED_A' != PCB pad net 'CTRL'",
      "details": {
        "designator": "R1",
        "pin": "2",
        "schematic_net": "LED_A",
        "pcb_net": "CTRL"
      }
    }
  ],
  "info": {
    "PAD_NET_CHANGED": {
      "count": 1,
      "examples": [
        "R1.2: pad net 'LED_A' -> 'CTRL'"
      ]
    }
  },
  "advice": {},
  "diff": {
    "components": [],
    "nets": [],
    "pads": [
      {
        "designator": "R1",
        "pad": "2",
        "change": "PAD_NET_CHANGED",
        "base_net": "LED_A",
        "head_net": "CTRL"
      }
    ],
    "board": []
  },
  "limitations": [
    "不替代完整 ERC/DRC；只做原理图—PCB—BOM 的确定性一致性核验。",
    "不反推 Gerber/钻孔文件的铜层连通性。",
    "总线、短接符号、层次端口尚未完全展开。",
    "无法恢复的引脚网络以 info 报告，不代表通过。"
  ]
}
```

</details>

## case4-cam-missing-drill

- 闸门：BLOCK；solid=1 info=0 advice=0
- 阻断代码：CAM_DRILL_MISSING

### 模型输出

## 结论

未通过（`passed=false`）。审查结果有 **1 个阻断项**（severity: solid），因此不能放行，也不能给出“通过”类结论。

## 阻断项解释

| 代码 | 级别 | 说明 |
|---|---|---|
| `CAM_DRILL_MISSING` | solid | 没有找到 Excellon 钻孔文件（`no Excellon drill file found`） |

该 finding 的 `details` 为空，未提供路径、层名或文件名等线索；本次 summary 中 info=0、advice=0，说明没有其他非阻断提示可供参考。**需要人工复核**具体缺失原因。

## 改版风险

- 钻孔数据缺失通常意味着 CAM 输出不完整，孔位与孔径无法在本流程内被确认。
- 若直接改版投产，可能带着不完整的制造数据流片；具体后果需人工评估，工具未作判断。

## 建议的人工复核

1. 确认是否在 CAM 导出时遗漏了 Excellon 钻孔输出（含单位、格式、层划分）。
2. 核对导出目录与审查所指向的工程是否为同一版本。
3. 确认该缺失属于导出遗漏，还是设计本身未生成钻孔数据。

## 工具无法验证的部分

- 不替代完整 ERC/DRC，仅做原理图—PCB—BOM 的确定性一致性核验。
- 不反推 Gerber/钻孔文件的铜层连通性。
- 总线、短接符号、层次端口尚未完全展开。
- 无法恢复的引脚网络以 info 报告，不代表通过。

### 守卫检查

- 阻断代码是否保留：True
- 未检测到可疑放行措辞

- 用量：{"prompt_tokens": 421, "completion_tokens": 550, "total_tokens": 971, "prompt_tokens_details": {"cached_tokens": 256}, "completion_tokens_details": {"reasoning_tokens": 203}, "prompt_cache_hit_tokens": 256, "prompt_cache_miss_tokens": 165}

<details><summary>确定性输入</summary>

```json
{
  "schema": "boardsentinel-review-v1",
  "case": "case4-cam-missing-drill",
  "project": "blink",
  "base": null,
  "passed": false,
  "summary": {
    "solid": 1,
    "info": 0,
    "advice": 0
  },
  "blocking": [
    {
      "code": "CAM_DRILL_MISSING",
      "severity": "solid",
      "message": "no Excellon drill file found",
      "details": {}
    }
  ],
  "info": {},
  "advice": {},
  "diff": null,
  "limitations": [
    "不替代完整 ERC/DRC；只做原理图—PCB—BOM 的确定性一致性核验。",
    "不反推 Gerber/钻孔文件的铜层连通性。",
    "总线、短接符号、层次端口尚未完全展开。",
    "无法恢复的引脚网络以 info 报告，不代表通过。"
  ]
}
```

</details>
