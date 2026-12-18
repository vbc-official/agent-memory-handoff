<#
.SYNOPSIS
    Run Agent Memory Handoff Delta Checkpoint verification and subagent brief packing.
.DESCRIPTION
    Windows PowerShell runner for agent-memory-handoff.
    Trình chạy PowerShell cho agent-memory-handoff: kiểm tra SHA-256 drift và nén brief subagent.
.PARAMETER Action
    Action to run: Verify, Pack, or Build.
.PARAMETER InputPath
    Path to handoff.json checkpoint file.
.PARAMETER Task
    Optional subagent task override when Action is Pack.
#>
[CmdletBinding()]
param(
    [ValidateSet("Verify", "Pack", "Build")]
    [string]$Action = "Verify",

    [string]$InputPath = "templates/sample-handoff.json",

    [string]$Task = ""
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path

switch ($Action) {
    "Verify" {
        & node (Join-Path $ScriptDir "delta_verifier.js") --input $InputPath
        exit $LASTEXITCODE
    }
    "Pack" {
        $PackerPath = Join-Path $ScriptDir "subagent_brief_packer.ts"
        if ($Task) {
            & node $PackerPath --input $InputPath --task $Task
        } else {
            & node $PackerPath --input $InputPath
        }
        exit $LASTEXITCODE
    }
    "Build" {
        & python (Join-Path $ScriptDir "handoff_builder.py") --input $InputPath --verify-drift
        exit $LASTEXITCODE
    }
}
