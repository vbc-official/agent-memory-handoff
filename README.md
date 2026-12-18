# agent-memory-handoff

**Save 75-90% session-resume & subagent-delegation tokens via Delta Checkpoints and SHA-256 drift detection.**
**Tiết kiệm 75-90% token bàn giao phiên làm việc và giao việc subagent nhờ Delta Checkpoint và phát hiện sai lệch SHA-256.**

---

## Overview / Tổng quan

Long-running AI coding sessions often burn thousands of tokens replaying full conversation histories or re-reading unchanged source files across context compactions and subagent handoffs.

`agent-memory-handoff` solves this with three lightweight, zero-dependency tools:

- **Delta Checkpoints (`handoff.json` & `SESSION_STATE.md <= 400 tokens`)**: Captures only the active goal, locked decisions, eliminated dead-ends, modified file ranges (`Lstart-Lend`), and SHA-256 hashes.
- **Subagent Brief Compression (`< 300 tokens`)**: Packs concise delegation briefs with `file:Lstart-Lend` pointers for parallel subagents.
- **SHA-256 Drift Detection**: Verifies which workspace files changed since the checkpoint so agents skip re-reading unchanged files.

*Tiếng Việt:* Thay vì nạp lại toàn bộ lịch sử hội thoại hay đọc lại các tệp không đổi, `agent-memory-handoff` nén trạng thái phiên xuống `<= 400 token`, đóng gói brief subagent `< 300 token` với con trỏ `file:Lstart-Lend`, và dùng mã băm SHA-256 để bỏ qua các tệp chưa thay đổi.

---

## Quick Start / Bắt đầu nhanh

### 1. Build or Verify a Delta Checkpoint (Python 3.12+)
```bash
python3 scripts/handoff_builder.py --input templates/sample-handoff.json --verify-drift
```

### 2. Pack a `< 300 Token` Subagent Brief (Node 26+ Native TypeScript)
```bash
node scripts/subagent_brief_packer.ts --input templates/sample-handoff.json --task "Audit auth middleware"
```

### 3. Verify Workspace SHA-256 Drift (Node.js)
```bash
node scripts/delta_verifier.js --input templates/sample-handoff.json
```

### 4. Convenience Runners (POSIX Bash & Windows PowerShell)
```bash
bash scripts/run_handoff.sh verify templates/sample-handoff.json
```

```powershell
.\scripts\Invoke-MemoryHandoff.ps1 -Action Verify -InputPath templates/sample-handoff.json
```

---

## Repository Structure / Cấu trúc kho mã

```text
agent-memory-handoff/
|-- assets/
|   `-- icon.svg
|-- references/
|   |-- delta-checkpoint-protocol.md
|   `-- subagent-brief-compression.md
|-- scripts/
|   |-- handoff_builder.py
|   |-- subagent_brief_packer.ts
|   |-- delta_verifier.js
|   |-- run_handoff.sh
|   `-- Invoke-MemoryHandoff.ps1
|-- skills/
|   `-- agent-memory-handoff/
|       `-- SKILL.md
|-- templates/
|   |-- sample-handoff.json
|   `-- session-state-template.md
|-- plugin.json
|-- SKILL.md
|-- README.md
`-- LICENSE
```

## License / Giấy phép

MIT License - Copyright (c) 2026 VBC.
