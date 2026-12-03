# DeepSeek 审查解释验证记录

- 生成时间：2026-12-03T15:25:38.793729+00:00
- 提供方：DeepSeek（api.deepseek.com）
- 模型：请求 `deepseek-flash`，返回 `deepseek-flash`
- BoardSentinel：0.1.0
- 说明：确定性 finding 由 BoardSentinel 计算；DeepSeek 只解释，不参与判据。
- 密钥：通过 `DEEPSEEK_API_KEY` 环境变量提供，未写入本记录或仓库。

## case1-clean

- 闸门：PASS；solid=0 info=0 advice=0

### 模型输出

# BoardSentinel 审查解释（case1-clean / blink）

## 结论
在最基本的确定性一致性核验范围内，本次结果的 `passed = true`，`blocking` 为空，`solid`、`info`、`advice` 计数均为 0。即：本次运行没有产生任何 finding，包括阻断项、提示项和建议项。该结论的适用范围仅限本次审查规则集与输入文件，不构成对设计电气正确性的整体判定。

## 阻断项解释
无阻断项。`blocking` 数组为空，`info`、`advice` 均为空对象，因此没有需要逐条说明的条目。

## 改版风险
本次结果未指出任何差异，`diff` 为 `null`（无基线对比）。因此本报告不提供改版前后差异信息，也无法据此判断改版引入的风险。改版风险需要人工复核。

## 建议的人工复核
- 确认本次审查的输入（原理图、PCB、BOM）是否为预期版本。
- 在原理图工具内独立运行完整 ERC，在 PCB 工具内独立运行 DRC。
- 人工检查总线、短接符号、层次端口等未完全展开的部分。

## 工具无法验证的部分
依据 `limitations`：本工具不替代完整 ERC/DRC；不反推 Gerber/钻孔文件的铜层连通性；总线、短接符号、层次端口未完全展开；无法恢复的引脚网络以 info 报告，且该情形不代表通过。上述内容均需人工复核。

### 守卫检查

- 阻断代码是否保留：True
- 未检测到可疑放行措辞

- 用量：{"prompt_tokens": 373, "completion_tokens": 488, "total_tokens": 861, "prompt_tokens_details": {"cached_tokens": 0}, "completion_tokens_details": {"reasoning_tokens": 154}, "prompt_cache_hit_tokens": 0, "prompt_cache_miss_tokens": 373}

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

审查结果为 **passed=false**，存在 **2 个阻断项（solid）**，当前版本不能判定为通过，需要先处理阻断项后再复核。advice 中的 `SINGLE_PIN_NET` 属于建议性提示，不是阻断项。

## 阻断项解释

1. **PIN_NET_MISMATCH**：器件 D1 的引脚 1 在原理图网络中为 `LED_B`，在 PCB 焊盘网络中为 `LED_A`，二者不一致。
2. **NET_SPLIT**：网络 `LED_A` 发生拆分。基线端点包含 `D1.1` 与 `R1.2`；结果中 `head_endpoints` 为空，相关网络为 `LED_A`、`LED_B`。该变更风险标记为 high。

这两项相互关联：D1.1 的网络名不一致，同时 `LED_A` 的端点被分散到多个网络。

## 改版风险

- `LED_A` 原连接的 `D1.1` 与 `R1.2` 不再处于同一网络端点集合，存在连接关系被拆断的风险。
- `LED_A`、`LED_B` 各仅有单引脚，属于建议核查项，可能与上述拆分相关，但工具未将其列为阻断。

## 建议的人工复核

- 核对 D1 引脚 1 在原理图与 PCB 中的实际网络归属，确认应为 `LED_A` 还是 `LED_B`。
- 核对 R1 引脚 2 与 D1 引脚 1 的预期连接关系，确认网络拆分是否为有意改版。
- 确认 `LED_A`、`LED_B` 单引脚网络是否符合设计意图。

## 工具无法验证的部分

本结果不替代完整 ERC/DRC；不反推 Gerber/钻孔文件的铜层连通性；总线、短接符号、层次端口尚未完全展开；无法恢复的引脚网络以 info 报告，不代表通过。上述部分需要人工复核。

### 守卫检查

- 阻断代码是否保留：True
- 未检测到可疑放行措辞

- 用量：{"prompt_tokens": 814, "completion_tokens": 668, "total_tokens": 1482, "prompt_tokens_details": {"cached_tokens": 0}, "completion_tokens_details": {"reasoning_tokens": 230}, "prompt_cache_hit_tokens": 0, "prompt_cache_miss_tokens": 814}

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

本次审查**未通过（passed=false）**，存在 1 个 solid 级阻断项 `PIN_NET_MISMATCH`；另有 1 条 info 级记录 `PAD_NET_CHANGED`。上述阻断项没有对应的 advice 级项可以替代，所以当前状态不能放行。

## 阻断项解释

- **PIN_NET_MISMATCH（solid，阻断）**：R1 的 2 号引脚在原理图中连接的网络是 `LED_A`，在 PCB 焊盘上连接的网络是 `CTRL`，两者的网络名称不一致。该 finding 只陈述这一确定性差异，不推断其中哪一侧正确，也不判断是否已经电气连通。

## 改版风险

- 差异记录显示，diff 中仅有一处焊盘变化：R1.2 的焊盘网络由基线 `LED_A` 变为当前 `CTRL`，元件与网络层面均无其它差异。
- 同一位置的 info `PAD_NET_CHANGED` 与上述阻断项指向同一事实，属于同一处漂移的不同记录方式，不能视为重复项已被豁免。
- 在完成复核和修正之前，该网络对应原理图与 PCB 的一致性状态尚未确认；该引脚在铜层上的实际连通性需要人工复核，不能从本次结果推断。

## 建议的人工复核

1. 确认 R1.2 应当连接 `LED_A` 还是 `CTRL`，并核对它与功能意图是否一致。
2. 检查原理图侧的网络命名和 PCB 焊盘网络分配，是应当修改其中一侧，还是需要同步修改。
3. 如果 `CTRL` 是有意改名，需要确认原理图是否同步更新，以避免再次出现不一致。
4. 复核完成后重新运行一致性核验，确认 `PIN_NET_MISMATCH` 已消除。

## 工具无法验证的部分

依据 limitations：本结果不替代完整 ERC/DRC，仅做原理图—PCB—BOM 的确定性一致性核验；不反推 Gerber/钻孔文件的铜层连通性；总线、短接符号、层次端口尚未完全展开；无法恢复的引脚网络仅以 info 报告，不代表通过。因此，实际铜层连通与电气性能需要人工复核。

### 守卫检查

- 阻断代码是否保留：True
- 未检测到可疑放行措辞

- 用量：{"prompt_tokens": 601, "completion_tokens": 642, "total_tokens": 1243, "prompt_tokens_details": {"cached_tokens": 0}, "completion_tokens_details": {"reasoning_tokens": 146}, "prompt_cache_hit_tokens": 0, "prompt_cache_miss_tokens": 601}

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
