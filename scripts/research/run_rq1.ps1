param(
  [string]$Start = "2003-01-01",
  [string]$End = "today",
  [int]$MaShort = 5,
  [int]$MaLong = 20,
  [int]$MinSegmentDays = 20,
  [int]$MergeGapDays = 0,
  [int]$TopN = 10,
  [int]$MaxSegments = 0,
  [switch]$ForceRefresh,
  [string]$CacheDir = "research/rq1/cache",
  [string]$OutputDir = "research/rq1/output",
  [string]$Industries = ""
)

$ErrorActionPreference = "Stop"
Set-Location (Resolve-Path "$PSScriptRoot\..\..")

$argsList = @(
  "-p", "3.12",
  "python", "-m", "rq1", "run",
  "--start", $Start,
  "--end", $End,
  "--ma-short", "$MaShort",
  "--ma-long", "$MaLong",
  "--min-segment-days", "$MinSegmentDays",
  "--merge-gap-days", "$MergeGapDays",
  "--top-n", "$TopN",
  "--max-segments", "$MaxSegments",
  "--cache-dir", $CacheDir,
  "--output-dir", $OutputDir
)

if ($ForceRefresh) { $argsList += "--force-refresh" }
if ($Industries -and $Industries.Trim().Length -gt 0) { $argsList += @("--industries", $Industries) }

uv run @argsList
