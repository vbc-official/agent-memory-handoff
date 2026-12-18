import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

interface ModifiedFile {
  path: string;
  lines: string;
  sha256: string;
  summary?: string;
}

interface HandoffCheckpoint {
  schema_version: string;
  checkpoint_id: string;
  updated_at: string;
  goal: string;
  locked_decisions: string[];
  eliminated_dead_ends: string[];
  modified_files: ModifiedFile[];
  next_actions: string[];
}

interface PackOptions {
  inputPath: string;
  taskOverride: string;
  maxTokens: number;
  format: "markdown" | "json";
}

const DEFAULT_MAX_TOKENS = 300;
const CURRENT_DIR = dirname(fileURLToPath(import.meta.url));

function estimateTokens(text: string): number {
  if (!text) return 0;
  return Math.ceil(text.length / 4);
}

function parseArgs(argv: string[]): PackOptions {
  let inputPath = "handoff.json";
  let taskOverride = "";
  let maxTokens = DEFAULT_MAX_TOKENS;
  let format: "markdown" | "json" = "markdown";

  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    const next = argv[i + 1];
    if (arg === "--input" && next) {
      inputPath = next;
      i += 1;
    } else if (arg === "--task" && next) {
      taskOverride = next;
      i += 1;
    } else if (arg === "--max-tokens" && next) {
      const parsed = Number.parseInt(next, 10);
      if (Number.isFinite(parsed) && parsed > 0) {
        maxTokens = parsed;
      }
      i += 1;
    } else if (arg === "--format" && (next === "json" || next === "markdown")) {
      format = next;
      i += 1;
    }
  }

  return { inputPath, taskOverride, maxTokens, format };
}

function renderBrief(
  data: HandoffCheckpoint,
  taskOverride: string,
  decisionLimit: number,
  deadEndLimit: number,
  fileLimit: number,
  includeSummary: boolean,
): string {
  const lines: string[] = [
    `## Subagent Brief (${data.checkpoint_id})`,
    `**Goal:** ${data.goal}`,
  ];

  if (taskOverride) {
    lines.push(`**Assigned Task:** ${taskOverride}`);
  }

  if (data.locked_decisions.length > 0 && decisionLimit > 0) {
    lines.push("**Locked Decisions:**");
    for (const item of data.locked_decisions.slice(0, decisionLimit)) {
      lines.push(`- ${item}`);
    }
  }

  if (data.eliminated_dead_ends.length > 0 && deadEndLimit > 0) {
    lines.push("**Avoid Dead-Ends:**");
    for (const item of data.eliminated_dead_ends.slice(0, deadEndLimit)) {
      lines.push(`- ${item}`);
    }
  }

  if (data.modified_files.length > 0 && fileLimit > 0) {
    lines.push("**File Pointers (skip unchanged):**");
    for (const file of data.modified_files.slice(0, fileLimit)) {
      const shortHash = file.sha256.slice(0, 6);
      const pointer = `\`${file.path}:${file.lines}\` [${shortHash}]`;
      if (includeSummary && file.summary) {
        lines.push(`- ${pointer} - ${file.summary}`);
      } else {
        lines.push(`- ${pointer}`);
      }
    }
  }

  if (data.next_actions.length > 0) {
    lines.push(`**Next:** ${data.next_actions[0]}`);
  }

  return lines.join("\n");
}

function packSubagentBrief(data: HandoffCheckpoint, options: PackOptions): string {
  const maxDecisions = data.locked_decisions.length;
  const maxDeadEnds = data.eliminated_dead_ends.length;
  const maxFiles = data.modified_files.length;

  let brief = renderBrief(data, options.taskOverride, maxDecisions, maxDeadEnds, maxFiles, true);
  if (estimateTokens(brief) < options.maxTokens) {
    return brief;
  }

  brief = renderBrief(data, options.taskOverride, maxDecisions, maxDeadEnds, maxFiles, false);
  if (estimateTokens(brief) < options.maxTokens) {
    return brief;
  }

  for (let cap = 3; cap >= 1; cap -= 1) {
    brief = renderBrief(data, options.taskOverride, cap, cap, Math.max(cap, 3), false);
    if (estimateTokens(brief) < options.maxTokens) {
      return brief;
    }
  }

  return brief.slice(0, Math.max(0, options.maxTokens * 4 - 4));
}

function main(): void {
  const options = parseArgs(process.argv.slice(2));
  const resolvedInput = resolve(process.cwd(), options.inputPath);
  const raw = readFileSync(resolvedInput, "utf-8");
  const checkpoint = JSON.parse(raw) as HandoffCheckpoint;

  const brief = packSubagentBrief(checkpoint, options);
  const estimatedTokens = estimateTokens(brief);

  if (options.format === "json") {
    console.log(
      JSON.stringify(
        {
          checkpoint_id: checkpoint.checkpoint_id,
          estimated_tokens: estimatedTokens,
          max_tokens: options.maxTokens,
          within_budget: estimatedTokens < options.maxTokens,
          packer_dir: CURRENT_DIR,
          brief,
        },
        null,
        2,
      ),
    );
    return;
  }

  console.log(brief);
  console.log(`\n[token_estimate: ${estimatedTokens}/${options.maxTokens}]`);
}

main();
