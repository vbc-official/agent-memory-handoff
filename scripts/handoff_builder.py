#!/usr/bin/env python3
"""Build, update, and verify compact Delta Checkpoints for agent memory handoff.

Maintains handoff.json and SESSION_STATE.md (<= 400 tokens) with goal,
locked decisions, eliminated dead-ends, modified file ranges (Lstart-Lend),
and SHA-256 hashes for deterministic drift detection.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

MAX_SESSION_STATE_TOKENS = 400
MAX_SUBAGENT_BRIEF_TOKENS = 300
SCHEMA_VERSION = "1.0.0"


def estimate_tokens(text: str) -> int:
    """Estimate token count using conservative 4-chars-per-token heuristic."""
    if not text:
        return 0
    return math.ceil(len(text) / 4)


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def compute_sha256(file_path: Path) -> str:
    """Compute lowercase SHA-256 hex digest of a file's raw bytes."""
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_file_spec(spec: str, workspace: Path) -> dict[str, str]:
    """Parse 'path[:Lstart-Lend[:summary]]' into a modified_files entry."""
    parts = spec.split(":", 2)
    rel_path = parts[0].replace("\\", "/").strip()
    lines = parts[1].strip() if len(parts) > 1 and parts[1].strip() else ""
    summary = parts[2].strip() if len(parts) > 2 and parts[2].strip() else "Updated file"

    target = (workspace / rel_path).resolve()
    if not target.is_file():
        raise FileNotFoundError(f"Referenced file not found: {rel_path}")

    if not lines:
        line_count = len(target.read_text(encoding="utf-8", errors="replace").splitlines())
        lines = f"L1-L{max(1, line_count)}"

    return {
        "path": rel_path,
        "lines": lines,
        "sha256": compute_sha256(target),
        "summary": summary,
    }


def render_session_state(data: dict[str, Any]) -> str:
    """Render compact SESSION_STATE.md constrained to <= 400 tokens."""
    decisions = data.get("locked_decisions", [])
    dead_ends = data.get("eliminated_dead_ends", [])
    files = data.get("modified_files", [])
    actions = data.get("next_actions", [])

    def build_md(
        max_dec: int,
        max_dead: int,
        max_files: int,
        include_summary: bool,
    ) -> str:
        lines = [
            "# SESSION_STATE",
            f"- **ID:** `{data.get('checkpoint_id', 'chk-unknown')}` | **Updated:** `{data.get('updated_at', '')}`",
            "",
            "## Goal",
            str(data.get("goal", "")).strip(),
            "",
            "## Locked Decisions",
        ]
        for item in decisions[:max_dec]:
            lines.append(f"- {item}")
        if not decisions:
            lines.append("- None")

        lines.extend(["", "## Eliminated Dead-Ends"])
        for item in dead_ends[:max_dead]:
            lines.append(f"- {item}")
        if not dead_ends:
            lines.append("- None")

        lines.extend(["", "## Modified Files (SHA-256)"])
        for entry in files[:max_files]:
            short_hash = str(entry.get("sha256", ""))[:8]
            pointer = f"`{entry.get('path', '')}:{entry.get('lines', 'L1-L1')}` [{short_hash}]"
            if include_summary and entry.get("summary"):
                lines.append(f"- {pointer} - {entry['summary']}")
            else:
                lines.append(f"- {pointer}")
        if not files:
            lines.append("- None")

        lines.extend(["", "## Next Actions"])
        for idx, act in enumerate(actions[:3], start=1):
            lines.append(f"{idx}. {act}")
        if not actions:
            lines.append("1. Resume from checkpoint")

        return "\n".join(lines) + "\n"

    candidate = build_md(len(decisions), len(dead_ends), len(files), True)
    if estimate_tokens(candidate) <= MAX_SESSION_STATE_TOKENS:
        return candidate

    candidate = build_md(len(decisions), len(dead_ends), len(files), False)
    if estimate_tokens(candidate) <= MAX_SESSION_STATE_TOKENS:
        return candidate

    for cap in (4, 3, 2, 1):
        candidate = build_md(cap, cap, max(cap, 3), False)
        if estimate_tokens(candidate) <= MAX_SESSION_STATE_TOKENS:
            return candidate

    return candidate[: MAX_SESSION_STATE_TOKENS * 4]


def verify_drift(data: dict[str, Any], workspace: Path) -> dict[str, Any]:
    """Compare current workspace SHA-256 hashes against checkpoint entries."""
    results: list[dict[str, str]] = []
    counts = {"UNCHANGED": 0, "DRIFTED": 0, "MISSING": 0}

    for entry in data.get("modified_files", []):
        rel_path = str(entry.get("path", ""))
        expected = str(entry.get("sha256", "")).lower()
        target = (workspace / rel_path).resolve()

        if not target.is_file():
            status = "MISSING"
            actual = ""
        else:
            actual = compute_sha256(target)
            status = "UNCHANGED" if actual == expected else "DRIFTED"

        counts[status] += 1
        results.append(
            {
                "path": rel_path,
                "lines": str(entry.get("lines", "")),
                "status": status,
                "expected_sha256": expected,
                "actual_sha256": actual,
            }
        )

    return {
        "checkpoint_id": data.get("checkpoint_id", ""),
        "total_files": len(results),
        "counts": counts,
        "has_drift": (counts["DRIFTED"] + counts["MISSING"]) > 0,
        "files": results,
    }


def merge_unique(existing: list[str], additions: list[str]) -> list[str]:
    """Append new items while preserving order and deduplicating."""
    seen = set(existing)
    merged = list(existing)
    for item in additions:
        cleaned = item.strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            merged.append(cleaned)
    return merged


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Create, update, and verify Delta Checkpoints (handoff.json & SESSION_STATE.md)."
    )
    parser.add_argument("--input", default="handoff.json", help="Path to input handoff JSON.")
    parser.add_argument("--output", default="", help="Path to write updated handoff JSON.")
    parser.add_argument("--output-md", default="", help="Optional path to write SESSION_STATE.md.")
    parser.add_argument("--workspace", default=".", help="Workspace root for relative paths.")
    parser.add_argument("--init", action="store_true", help="Initialize a new checkpoint.")
    parser.add_argument("--update", action="store_true", help="Update an existing checkpoint.")
    parser.add_argument("--verify-drift", action="store_true", help="Verify SHA-256 drift against workspace.")
    parser.add_argument("--goal", default="", help="Active task goal.")
    parser.add_argument("--decision", action="append", default=[], help="Locked decision (repeatable).")
    parser.add_argument("--dead-end", action="append", default=[], help="Eliminated dead-end (repeatable).")
    parser.add_argument(
        "--file",
        action="append",
        default=[],
        help="Modified file spec: path[:Lstart-Lend[:summary]] (repeatable).",
    )
    parser.add_argument("--next-action", action="append", default=[], help="Next action (repeatable).")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON output.")
    return parser


def main() -> int:
    args = build_arg_parser().parse_args()
    workspace = Path(args.workspace).resolve()
    input_path = Path(args.input)
    if not input_path.is_absolute():
        input_path = (workspace / input_path).resolve()

    if args.init:
        now = utc_now_iso()
        checkpoint_id = f"chk-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"
        data: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "checkpoint_id": checkpoint_id,
            "created_at": now,
            "updated_at": now,
            "workspace_root": ".",
            "goal": args.goal or "Unspecified goal",
            "locked_decisions": [],
            "eliminated_dead_ends": [],
            "modified_files": [],
            "next_actions": [],
            "token_budget": {
                "session_state_tokens": 0,
                "max_session_state_tokens": MAX_SESSION_STATE_TOKENS,
                "subagent_brief_tokens": 0,
                "max_subagent_brief_tokens": MAX_SUBAGENT_BRIEF_TOKENS,
            },
        }
    else:
        if not input_path.is_file():
            print(f"Error: Checkpoint file not found: {input_path}", file=sys.stderr)
            return 2
        data = json.loads(input_path.read_text(encoding="utf-8"))

    if args.init or args.update:
        if args.goal:
            data["goal"] = args.goal.strip()
        if args.decision:
            data["locked_decisions"] = merge_unique(data.get("locked_decisions", []), args.decision)
        if args.dead_end:
            data["eliminated_dead_ends"] = merge_unique(data.get("eliminated_dead_ends", []), args.dead_end)
        if args.next_action:
            data["next_actions"] = merge_unique(data.get("next_actions", []), args.next_action)
        if args.file:
            by_path = {entry["path"]: entry for entry in data.get("modified_files", [])}
            for spec in args.file:
                parsed = parse_file_spec(spec, workspace)
                by_path[parsed["path"]] = parsed
            data["modified_files"] = list(by_path.values())
        data["updated_at"] = utc_now_iso()

    session_md = render_session_state(data)
    md_tokens = estimate_tokens(session_md)
    data.setdefault("token_budget", {})
    data["token_budget"]["session_state_tokens"] = md_tokens
    data["token_budget"]["max_session_state_tokens"] = MAX_SESSION_STATE_TOKENS

    if args.output or args.init or args.update:
        out_json = Path(args.output) if args.output else input_path
        if not out_json.is_absolute():
            out_json = (workspace / out_json).resolve()
        out_json.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    if args.output_md:
        out_md = Path(args.output_md)
        if not out_md.is_absolute():
            out_md = (workspace / out_md).resolve()
        out_md.write_text(session_md, encoding="utf-8")

    drift_report = verify_drift(data, workspace)

    if args.json:
        payload = {
            "checkpoint_id": data.get("checkpoint_id"),
            "session_state_tokens": md_tokens,
            "max_session_state_tokens": MAX_SESSION_STATE_TOKENS,
            "within_budget": md_tokens <= MAX_SESSION_STATE_TOKENS,
            "drift": drift_report,
        }
        print(json.dumps(payload, indent=2))
    else:
        print(
            f"[handoff_builder] checkpoint={data.get('checkpoint_id')} "
            f"session_state_tokens={md_tokens}/{MAX_SESSION_STATE_TOKENS}"
        )
        for item in drift_report["files"]:
            print(f"  - {item['status']}: {item['path']}:{item['lines']}")
        if not args.verify_drift:
            print("\n" + session_md.rstrip())

    if args.verify_drift and drift_report["has_drift"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
