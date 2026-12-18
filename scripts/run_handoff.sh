#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ACTION="${1:-verify}"
INPUT_FILE="${2:-templates/sample-handoff.json}"
TASK_OVERRIDE="${3:-}"

case "$ACTION" in
  verify)
    node "$SCRIPT_DIR/delta_verifier.js" --input "$INPUT_FILE"
    ;;
  pack)
    if [ -n "$TASK_OVERRIDE" ]; then
      node "$SCRIPT_DIR/subagent_brief_packer.ts" --input "$INPUT_FILE" --task "$TASK_OVERRIDE"
    else
      node "$SCRIPT_DIR/subagent_brief_packer.ts" --input "$INPUT_FILE"
    fi
    ;;
  build)
    python3 "$SCRIPT_DIR/handoff_builder.py" --input "$INPUT_FILE" --verify-drift
    ;;
  *)
    echo "Usage: $0 {verify|pack|build} [handoff.json] [task_override]" >&2
    exit 2
    ;;
esac
