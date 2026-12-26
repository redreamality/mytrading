$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$dir = (Resolve-Path -LiteralPath "$PSScriptRoot/../../data/model-release-daily").Path
$symbols = 'hk09988','hk01810','hk03690','hk00700','hk09888','hk00020','hk01024','usMETA.OQ'
$cutoff = '2026-12-10'

function Get-ReleaseBars($symbol) {
    foreach ($year in 2022..2026) {
        $end = if ($year -eq 2026) { $cutoff } else { "$year-12-31" }
        $url = "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=$symbol,day,$year-01-01,$end,640,"
        $result = Invoke-RestMethod -Uri $url -TimeoutSec 12 -MaximumRetryCount 2 -RetryIntervalSec 1
        if ($result.code -ne 0 -or !$result.data.$symbol.day) {
            throw "Missing data for $symbol $year"
        }
        foreach ($bar in $result.data.$symbol.day) {
            [pscustomobject]@{date=$bar[0]; open=$bar[1]; close=$bar[2]; volume=$bar[5]}
        }
    }
}

function Test-ReleaseBars($symbol, $records) {
    $benchmark = if ($symbol.StartsWith('hk')) { 'hk02800' } else { 'usQQQ.OQ' }
    $calendar = @(Import-Csv -LiteralPath "$dir/$benchmark.csv" |
        Where-Object { [double]$_.volume -gt 0 -and $_.date -le $cutoff } |
        Select-Object -ExpandProperty date)
    if ($records[0].date -ne $calendar[0] -or $records[-1].date -ne $calendar[-1]) {
        throw "Check range $symbol $($records[0].date) to $($records[-1].date)"
    }
    $lastDate = ''
    $lastClose = $null
    $large = @()
    $zero = @()
    $dates = @{}
    foreach ($r in $records) {
        if ($r.date -le $lastDate -or [double]$r.open -le 0 -or [double]$r.close -le 0 -or
            $null -eq $r.volume -or [double]$r.volume -lt 0) {
            throw "Invalid bar $symbol $($r.date)"
        }
        $lastDate = $r.date
        if ([double]$r.volume -eq 0) {
            $zero += $r.date
            continue
        }
        $dates[$r.date] = $true
        if ($lastClose) {
            $change = ([double]$r.close / $lastClose - 1) * 100
            if ([math]::Abs($change) -ge 25) {
                $large += '{0}:{1:F2}%' -f $r.date, $change
            }
        }
        $lastClose = [double]$r.close
    }
    $missing = @($calendar | Where-Object { !$dates.ContainsKey($_) })
    $extra = @($dates.Keys | Where-Object { $_ -notin $calendar })
    Write-Host "$symbol $($records[0].date)..$lastDate traded=$($dates.Count)/$($calendar.Count) zero=[$zero] missing=[$missing] extra=[$extra] moves>=25%=[$large]"
}

$failures = @()
foreach ($symbol in $symbols) {
    try {
        $path = "$dir/$symbol.csv"
        if (Test-Path -LiteralPath $path) {
            $records = @(Import-Csv -LiteralPath $path)
            Test-ReleaseBars $symbol $records
        } else {
            $records = @(Get-ReleaseBars $symbol)
            Test-ReleaseBars $symbol $records
            $records | Export-Csv -LiteralPath $path -NoClobber -Encoding utf8BOM
        }
    } catch {
        $failures += $symbol
        Write-Warning "$symbol $($_.Exception.Message)"
    }
}
Write-Host "Sync Report: total=$($symbols.Count) failed=$($failures.Count) [$failures]"
if ($failures) { throw "Incomplete release expansion: $failures" }
