# Changelog

## v0.1.1 — 2026-12-04

- `gate --base-ref` resolves a git ref into a temporary worktree.
- `net_aliases` and `known exceptions` with `NET_ALIAS_APPLIED` / `EXCEPTION_APPLIED`.
- MCP `boardsentinel_cam` tool; action self-test for clean/blocked paths.
- Windows CI; self-contained HTML report; SARIF 2.1.0.
- ZIP path-traversal/size hardening and `UNSUPPORTED_SEMANTIC` reporting.
- `cam --manifest` verifies artifact/project hashes and blocks stale evidence.
- Real-project diff validation (ESP32_S3_Central_Control, 80 designators, ~1.6 s).

## v0.1.0 — 2026-12-04

- Parse EasyEDA Pro `.eprj3` V3 logs (DOCHEAD, ticket resolution, deletion).
- Rebuild schematic pin nets and PCB pad nets; cross-check schematic/PCB/BOM.
- Semantic revision diff: net split/merge/rename, components, pad nets, stackup/outline.
- Structural CAM checks: Gerber layer set, outline bbox, drill presence/minimum, BOM/CPL designators.
- CLI, JSON/Markdown/HTML/SARIF reports; GitHub Action; read-only MCP server.
- Four runnable cases (clean, net split, pad-net drift, missing drill).
- DeepSeek `deepseek-flash` explanation verification record.

Known limits: not a full ERC/DRC; no copper-connectivity reconstruction; bus/short/hierarchical semantics are reported as unsupported when encountered.