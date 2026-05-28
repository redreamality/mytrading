param(
  [string]$Start = "2024-01-01",
  [string]$End = "2024-06-30",
  [string]$Symbols = "600519,000858",
  [string]$CacheDir = "research/rq2/cache",
  [string]$OutputDir = "research/rq2/output-smoke",
  [switch]$ForceRefresh
)

$ErrorActionPreference = "Stop"

$args = @{
  Start = $Start
  End = $End
  Symbols = $Symbols
  CacheDir = $CacheDir
  OutputDir = $OutputDir
}

if ($ForceRefresh) { $args.ForceRefresh = $true }

& "$PSScriptRoot/run_rq2.ps1" @args

"Smoke report generated: $OutputDir/report.html"
