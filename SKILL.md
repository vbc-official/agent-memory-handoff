---
name: agent-memory-handoff
description: Use when handing off long-running coding sessions, resuming compacted context, or delegating subagent tasks to save 75-90% tokens via Delta Checkpoints and SHA-256 drift detection. | Kích hoạt khi bàn giao phiên làm việc dài, khôi phục ngữ cảnh bị nén, hoặc giao việc subagent nhằm tiết kiệm 75-90% token bằng Delta Checkpoint và phát hiện sai lệch SHA-256.
---

# agent-memory-handoff

> **Language Rule / Quy tắc ngôn ngữ:** Respond in the same language as the user (English or Vietnamese). Keep file paths, CLI commands, `Lstart-Lend` pointers, and SHA-256 hashes exact. / Phản hồi cùng ngôn ngữ với người dùng (tiếng Anh hoặc tiếng Việt). Giữ nguyên đường dẫn tệp, lệnh CLI, con trỏ `Lstart-Lend` và mã băm SHA-256.

Save **75-90% session-resume and subagent-delegation tokens** by replacing full-history transcript replay with **Delta Checkpoints** (`handoff.json` + `SESSION_STATE.md <= 400 tokens`) and cryptographic **SHA-256 drift detection**.

## Core Capabilities / Tính năng cốt lõi

1. **Delta Checkpoint Builder (`scripts/handoff_builder.py`)**
   - Creates, updates, and verifies `handoff.json` and `SESSION_STATE.md` (`<= 400 tokens`).
   - Stores active `goal`, `locked_decisions`, `eliminated_dead_ends`, `modified_files` (`path`, `Lstart-Lend`, `sha256`, `summary`), and `next_actions`.
   - Runs `--verify-drift` to detect which files changed since the last checkpoint.
2. **Subagent Brief Packer (`scripts/subagent_brief_packer.ts`)**
   - Node 26 native ESM type-stripping script.
   - Packs a `< 300 token` delegation brief from `handoff.json` with exact `file:Lstart-Lend` pointers and 6-char SHA-256 prefixes.
3. **SHA-256 Delta Verifier (`scripts/delta_verifier.js`)**
   - Compares current workspace file SHA-256 digests against `handoff.json`.
   - Marks each file `UNCHANGED` (`SKIP_REREAD`), `DRIFTED` (`REREAD_REQUIRED`), or `MISSING` so agents never waste tokens re-reading unchanged files.

## Standard Workflow / Quy trình chuẩn

### 1. Verify Drift Before Resuming / Kiểm tra sai lệch trước khi tiếp tục
```bash
node scripts/delta_verifier.js --input handoff.json
```
- If `UNCHANGED`: skip `read_file` on those files and trust the checkpoint summary.
- If `DRIFTED`: re-read only the drifted files before making edits.

### 2. Pack a Subagent Brief (< 300 Tokens) / Nén Brief cho Subagent
```bash
node scripts/subagent_brief_packer.ts --input handoff.json --task "Implement token refresh endpoint"
```

### 3. Update Checkpoint Before Session End / Cập nhật Checkpoint trước khi kết thúc phiên
```bash
python3 scripts/handoff_builder.py --input handoff.json --update \
  --file "src/auth/session.ts:L12-L84:Added refresh rotation" \
  --decision "Store token family IDs in Redis with 7-day TTL" \
  --output-md SESSION_STATE.md
```

## References / Tài liệu tham khảo

- [references/delta-checkpoint-protocol.md](references/delta-checkpoint-protocol.md) - Canonical `handoff.json` schema, SHA-256 drift rules, and hard token limits.
- [references/subagent-brief-compression.md](references/subagent-brief-compression.md) - `< 300 token` subagent brief packing and `file:Lstart-Lend` pointer format.
- [templates/sample-handoff.json](templates/sample-handoff.json) - Sample Delta Checkpoint ready for verification.
- [templates/session-state-template.md](templates/session-state-template.md) - Compact `SESSION_STATE.md` template.
