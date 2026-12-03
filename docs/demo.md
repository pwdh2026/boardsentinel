# 演示视频脚本（3 分钟）

目标：让评委在 3 分钟内看懂“单快照审图”和“改版闸门”的区别，并看到真实运行结果。

## 0:00–0:25 钩子

画面：一张 PCB 改版 PR / 两个 `.eprj3` 目录对比。

旁白：

> AI 已经会改板了，但改完之后，谁敢直接发板？
> 这个 PR 把原理图里的 `LED_A` 拆成了两个网络，PCB 的两个焊盘还挂在旧网络上。
> ERC 看不出跨版本的回归，Gerber 也不会告诉你它是上一版导出的。
> BoardSentinel 就是给硬件改版做的 CI 守门员。

## 0:25–0:55 干净工程放行

终端：

```bash
python -m boardsentinel gate cases/case1-clean/project
```

预期：

```text
BoardSentinel: blink - PASS
  solid=0 info=0 advice=0
```

旁白：这是官方 skill 生成的 blink 工程；原理图、PCB、BOM 级数据一致，放行。

## 0:55–1:35 语义 diff

终端：

```bash
python -m boardsentinel diff \
  cases/case2-net-split/base cases/case2-net-split/head
```

预期要点：

```text
[net/high] LED_A NET_SPLIT the net's pins are now spread over multiple nets
```

旁白：不是文本 diff，而是把两版日志重建为网络模型。旧版 `LED_A` 的两个引脚，现在一个在 `LED_A`、一个在 `LED_B`，被判为高风险的网络拆分。

## 1:35–2:20 闸门拦截与证据

终端：

```bash
python -m boardsentinel gate cases/case2-net-split/head \
  --base cases/case2-net-split/base --report /tmp/gate.md
echo $?   # 1
```

预期要点：

```text
[BLOCK] PIN_NET_MISMATCH: D1.1: schematic net 'LED_B' != PCB pad net 'LED_A'
[BLOCK] NET_SPLIT: ...
```

打开报告，指出：

- 阻断项 / 其余发现（信任分级）；
- 工程文件 SHA-256；
- “本工具看不见什么”。

旁白：gate 返回 1，CI 可以直接拦下 PR；报告把放行对象绑定到具体文件哈希。

## 2:05–2:35 交付包结构核验

终端：

```bash
python -m boardsentinel gate cases/case1-clean/project   --artifacts tests/fixtures/blink-exports --html /tmp/gate.html
```

旁白：不仅看工程文件，还看真正发给板厂的那一包：Gerber 层、板框、钻孔、BOM/CPL 位号。缺钻孔文件的 case4 会返回 `CAM_DRILL_MISSING`。

## 2:35–2:50 交付包证据

终端：

```bash
python -m boardsentinel manifest cases/case1-clean/project \
  --artifact exports/gerber.zip --out manifest.json
python -m boardsentinel verify-manifest manifest.json
```

旁白：如果 Gerber 是上一版导出的，哈希对不上；交付前就能发现。

## 2:50–3:00 收尾

字幕：

- `#嘉立创EDA AI生态热身赛`（提交前与官网核对）
- GitHub: `<repo-url>`
- MIT License

旁白：BoardSentinel 不替代 ERC/DRC，也不做一键修复；它补的是“改版之后、发板之前”这一层。

## 录制清单

- [ ] 终端字体 ≥ 18pt，深色背景，关闭无关窗口
- [ ] 命令逐条执行，保留真实耗时
- [ ] 不用预设输出；所有截图来自本仓库命令
- [ ] 不出现 API Key、个人信息、桌面隐私
- [ ] 视频 ≤ 3 分钟，MP4/H.264，1080p
- [ ] 发布平台：B 站 / 立创开源 / GitHub Release 三选一以上
- [ ] 视频简介与 README 都保留统一参赛话题
- [ ] 视频在评审期间保持可访问（不要设私密/删除）