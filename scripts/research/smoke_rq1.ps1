param(
  [string]$Start = "2020-01-01",
  [string]$End = "2020-06-30",
  [string]$Industries = "801010,801030,801080",
  [int]$MaxSegments = 3,
  [string]$CacheDir = "research/rq1/cache",
  [string]$OutputDir = "research/rq1/output-smoke",
  [switch]$ForceRefresh
)

$ErrorActionPreference = "Stop"

$args = @{
  Start = $Start
  End = $End
  Industries = $Industries
  MaxSegments = $MaxSegments
  CacheDir = $CacheDir
  OutputDir = $OutputDir
}

if ($ForceRefresh) { $args.ForceRefresh = $true }

& "$PSScriptRoot/run_rq1.ps1" @args

"Smoke report generated: $OutputDir/report.html"
