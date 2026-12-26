$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
$dir='data/model-release-daily'
[void][IO.Directory]::CreateDirectory((Join-Path (Get-Location).Path $dir))
foreach($symbol in 'usGOOGL.OQ','usQQQ.OQ','usNVDA.OQ','usMSFT.OQ','usAMZN.OQ','usANT.OQ','usAVGO.OQ','hk00100','hk02513','hk02800'){
    $first=2022
    if($symbol -in 'usANT.OQ','hk02513','hk00100','usAVGO.OQ'){$first=2026}
    $records=foreach($year in $first..2026){
        $end="$year-12-31"
        if($year -eq 2026){$end='2026-12-10'}
        $url="https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=$symbol,day,$year-01-01,$end,640,"
        $result=Invoke-RestMethod -TimeoutSec 12 -MaximumRetryCount 2 $url
        if($result.code -ne 0 -or !$result.data.$symbol.day){throw "Missing $symbol $year"}
        foreach($bar in $result.data.$symbol.day){
            [pscustomobject]@{date=$bar[0];open=$bar[1];close=$bar[2];volume=$bar[5]}
        }
    }
    $records|Export-Csv -NoTypeInformation -Encoding utf8BOM -LiteralPath "$dir/$symbol.csv"
}
