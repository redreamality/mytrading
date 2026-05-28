param(
  [string]$Start = "2024-01-01",
  [string]$End = "today",
  [switch]$ForceRefresh,
  [string]$CacheDir = "research/rq2/cache",
  [string]$OutputDir = "research/rq2/output",
  [string]$Symbols = ""
)

$ErrorActionPreference = "Stop"
Set-Location (Resolve-Path "$PSScriptRoot\..\..")

$argsList = @(
  "-p", "3.12",
  "python", "-m", "rq2", "run",
  "--start", $Start,
  "--end", $End,
  "--cache-dir", $CacheDir,
  "--output-dir", $OutputDir
)

if ($ForceRefresh) { $argsList += "--force-refresh" }
if ($Symbols -and $Symbols.Trim().Length -gt 0) { $argsList += @("--symbols", $Symbols) }

uv run @argsList
