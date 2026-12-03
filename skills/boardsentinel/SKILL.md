---
name: boardsentinel
description: >-
  Review a JLCEDA / EasyEDA Pro .eprj3 hardware revision before fabrication.
  Use when the user asks to check a PCB/schematic revision, compare two
  .eprj3 projects, review a hardware PR, or decide whether a board can be
  released/fabricated. Deterministic, read-only; never claims a pass when the
  gate is blocked.
---

# BoardSentinel review skill

Use this skill when the user wants a **revision-level** review of an EasyEDA
Pro `.eprj3` project, especially before sending Gerber/BOM to fabrication.

## Workflow

1. Identify the project directory and, if available, the baseline revision
   (a Git worktree, tag, or a second `.eprj3` directory).
2. Prefer the MCP tools when available:
   - `boardsentinel_gate` with `project` and optional `base` — release decision;
   - `boardsentinel_diff` — explain what changed between revisions;
   - `boardsentinel_check` — snapshot-only cross-check.
   Otherwise run the CLI:
   ```bash
   boardsentinel gate <project> --base <base> --report report.md
   boardsentinel diff <base> <project>
   ```
3. Report the result in this order:
   - gate status (`PASS` / `BLOCK`) and blocking findings;
   - revision changes (net split/merge/rename, component/footprint changes,
     pad-net drift);
   - info/advice findings, clearly marked as non-blocking;
   - what the tool could not verify.

## Trust rules (must follow)

- `solid` findings are mechanically derived; only codes in the policy's
  `fail_on` block a release.
- `AUTONET_NAME_DIFF` and `GROUND_NET_ALIAS` are **info**, not proof of a
  disconnect. Never describe them as a confirmed short.
- `SCH_NETLIST_UNAVAILABLE` / `COMPONENT_NETLIST_EMPTY` / `UNCONNECTED_PIN`
  are limitations of recovery, not a pass.
- Never fabricate a passing result. If the gate returns `passed=false`,
  report the exact blocking codes and ask for a human decision.

## Limitations

- Not a replacement for full ERC/DRC.
- No Gerber copper connectivity reconstruction.
- Bus, short-symbol and hierarchical-port semantics are not fully expanded;
  the tool reports these as diagnostics when encountered.