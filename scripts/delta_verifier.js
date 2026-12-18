import { createHash } from "node:crypto";
import { existsSync, readFileSync } from "node:fs";
import { resolve } from "node:path";

function parseArgs(argv) {
  let inputPath = "handoff.json";
  let workspace = ".";
  let jsonOutput = false;

  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    const next = argv[i + 1];
    if (arg === "--input" && next) {
      inputPath = next;
      i += 1;
    } else if (arg === "--workspace" && next) {
      workspace = next;
      i += 1;
    } else if (arg === "--json") {
      jsonOutput = true;
    }
  }

  return { inputPath, workspace, jsonOutput };
}

function sha256File(filePath) {
  const bytes = readFileSync(filePath);
  return createHash("sha256").update(bytes).digest("hex");
}

function main() {
  const opts = parseArgs(process.argv.slice(2));
  const workspaceRoot = resolve(process.cwd(), opts.workspace);
  const checkpointPath = resolve(workspaceRoot, opts.inputPath);

  if (!existsSync(checkpointPath)) {
    console.error(`Error: Checkpoint file not found: ${checkpointPath}`);
    process.exit(2);
  }

  const checkpoint = JSON.parse(readFileSync(checkpointPath, "utf-8"));
  const files = Array.isArray(checkpoint.modified_files) ? checkpoint.modified_files : [];

  const counts = { UNCHANGED: 0, DRIFTED: 0, MISSING: 0 };
  const results = [];

  for (const entry of files) {
    const relPath = String(entry.path || "");
    const expected = String(entry.sha256 || "").toLowerCase();
    const targetPath = resolve(workspaceRoot, relPath);

    let status = "MISSING";
    let actual = "";
    if (existsSync(targetPath)) {
      actual = sha256File(targetPath);
      status = actual === expected ? "UNCHANGED" : "DRIFTED";
    }

    counts[status] += 1;
    results.push({
      path: relPath,
      lines: entry.lines || "",
      status,
      action: status === "UNCHANGED" ? "SKIP_REREAD" : "REREAD_REQUIRED",
      expected_sha256: expected,
      actual_sha256: actual,
    });
  }

  const hasDrift = counts.DRIFTED + counts.MISSING > 0;

  if (opts.jsonOutput) {
    console.log(
      JSON.stringify(
        {
          checkpoint_id: checkpoint.checkpoint_id || "",
          total_files: results.length,
          counts,
          has_drift: hasDrift,
          files: results,
        },
        null,
        2,
      ),
    );
  } else {
    console.log(
      `[delta_verifier] checkpoint=${checkpoint.checkpoint_id || "unknown"} ` +
        `unchanged=${counts.UNCHANGED} drifted=${counts.DRIFTED} missing=${counts.MISSING}`,
    );
    for (const item of results) {
      console.log(`  - ${item.status} (${item.action}): ${item.path}:${item.lines}`);
    }
  }

  process.exit(hasDrift ? 1 : 0);
}

main();
