# Delta Checkpoint Protocol | Giao thức Delta Checkpoint

> **Language Rule / Quy tắc ngôn ngữ:** Technical specifications are presented in English with Vietnamese section summaries for bilingual agent teams. / Tài liệu kỹ thuật trình bày bằng tiếng Anh kèm tóm tắt tiếng Việt cho đội ngũ agent song ngữ.

## 1. Purpose & Token Economics / Mục đích & Kinh tế Token

Traditional session handoffs replay full conversation transcripts (8,000-40,000+ tokens). The **Delta Checkpoint Protocol** replaces full-history replay with a bounded state snapshot (`handoff.json` + `SESSION_STATE.md` <= 400 tokens) plus cryptographic **SHA-256** file hashes.

*Tóm tắt:* Thay vì nạp lại toàn bộ lịch sử hội thoại, giao thức Delta Checkpoint chỉ lưu trạng thái cốt lõi (`<= 400 tokens`) kèm mã băm SHA-256 của từng tệp đã sửa.

## 2. Canonical Schema (`handoff.json`)

Every checkpoint MUST contain:

- `schema_version`: `"1.0.0"`
- `checkpoint_id`: Unique monotonic or timestamped ID (e.g. `chk-20261218-001`)
- `created_at` / `updated_at`: ISO-8601 UTC timestamps
- `workspace_root`: Relative root (`.` by default; never hardcode local user paths)
- `goal`: Single-sentence active objective
- `locked_decisions`: Array of irreversible architectural/design choices already agreed upon
- `eliminated_dead_ends`: Array of failed approaches so the next agent never repeats them
- `modified_files`: Array of `{ path, lines, sha256, summary }`
  - `path`: POSIX relative path (`src/auth/session.ts`)
  - `lines`: Exact `Lstart-Lend` range (`L10-L85`)
  - `sha256`: Lowercase 64-char hex digest of the file at checkpoint time
  - `summary`: <= 12 words describing the change
- `next_actions`: Ordered list of remaining tasks (1-5 items)
- `token_budget`: Estimated token counts (`session_state_tokens <= 400`, `subagent_brief_tokens <= 300`)

## 3. SHA-256 Drift Detection Rules / Quy tắc phát hiện sai lệch SHA-256

Before resuming work or delegating to a subagent, run `delta_verifier.js` or `handoff_builder.py --verify-drift`:

| Status | Meaning | Agent Action |
| :--- | :--- | :--- |
| `UNCHANGED` | Current file SHA-256 matches checkpoint | **Skip re-reading**; trust `lines` and `summary` |
| `DRIFTED` | File SHA-256 differs from checkpoint | **Re-read** only the drifted file before editing |
| `MISSING` | File no longer exists at `path` | Update checkpoint or investigate deletion |

## 4. Hard Limits / Giới hạn bắt buộc

1. `SESSION_STATE.md` MUST stay **<= 400 tokens** (estimated as `ceil(chars / 4)` or word-based heuristic).
2. Never store raw file contents, stack traces, or full command logs inside `handoff.json`.
3. Never store secrets, tokens, or personal data in checkpoints.
