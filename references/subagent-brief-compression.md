# Subagent Brief Compression | Nén Brief Giao Việc Subagent

> **Language Rule / Quy tắc ngôn ngữ:** Use this specification to pack `< 300 token` delegation briefs for subagents without losing file or decision context. / Dùng đặc tả này để nén brief giao việc subagent dưới 300 token mà không mất ngữ cảnh.

## 1. Why `< 300 Tokens`? / Tại sao dưới 300 Token?

When a parent agent delegates to N subagents in parallel, pasting 5,000 tokens of background per subagent wastes `N * 5,000` input tokens and dilutes attention. A compressed brief gives each subagent **only**:

1. **Goal** (1 line)
2. **Task Override** (optional specific sub-task for this worker)
3. **Locked Decisions** (bulleted, <= 3 items)
4. **Dead-Ends to Avoid** (bulleted, <= 3 items)
5. **Exact File Pointers** (`path:Lstart-Lend` + 6-char hash prefix)
6. **Next Action** (1-2 items)

## 2. Pointer Format / Định dạng con trỏ tệp

Instead of pasting code snippets, emit compact pointers:

```text
- plugin.json:L1-L18 [sha256:a1b2c3] - Plugin manifest and bilingual metadata
```

Subagents read only the referenced line ranges (`read_file` with `StartLine`/`EndLine`), saving 75-90% of discovery tokens.

## 3. Token Budget Enforcement / Kiểm soát ngân sách Token

`scripts/subagent_brief_packer.ts` enforces `--max-tokens 300` by:
1. Rendering the full structured brief.
2. Estimating tokens (`Math.ceil(text.length / 4)`).
3. Progressively trimming optional summaries, then truncating older dead-ends/decisions while preserving `goal`, `task`, and `file:Lstart-Lend` pointers.
