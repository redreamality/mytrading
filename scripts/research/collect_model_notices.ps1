$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$rows = [Collections.Generic.List[object]]::new()
function Add-Notice($maker,$model,$date,$utc,$kind,$url) {
    $rows.Add([ordered]@{maker=$maker;model=$model;date=$date;utc=$utc;evidence=$kind;source=$url})
}
$rss='https://openai.com/news/rss.xml'
$items=([xml](Invoke-WebRequest $rss).Content).SelectNodes('//item')
$slugs='chatgpt gpt-4 hello-gpt-4o introducing-openai-o1-preview openai-o3-mini gpt-4-1 introducing-o3-and-o4-mini introducing-gpt-5 gpt-5-1 introducing-gpt-5-2 introducing-gpt-5-3-codex introducing-gpt-5-4 introducing-gpt-5-5 gpt-5-6 gpt-6-astra introducing-gpt-6-sol-and-luna introducing-gpt-6-1-sol introducing-gpt-6-1-terra introducing-gpt-6-2-astra-sol'.Split(' ')
foreach($s in $slugs){
    $item=$items|Where-Object {$_.link -eq "https://openai.com/index/$s"}|Select-Object -First 1
    if(!$item){throw "Missing RSS item: $s"}
    $t=[DateTimeOffset]::Parse($item.pubDate).UtcDateTime
    $m=$t.ToString('yyyy-MM-ddTHH:mmZ')
    if($m.EndsWith('00:00Z')){$m=''}
    Add-Notice OpenAI $item.title.InnerText $t.ToString('yyyy-MM-dd') $m '官方 RSS；非直播实测' $item.link
}
function Read-Page($u){ (Invoke-WebRequest -TimeoutSec 20 -MaximumRetryCount 2 $u).Content }
$google='https://blog.google/'
$gpaths=@('technology/ai/google-gemini-ai/','technology/ai/google-gemini-next-generation-model-february-2024/','technology/google-deepmind/google-gemini-ai-update-december-2024/','technology/google-deepmind/gemini-model-thinking-updates-march-2025/','products/gemini/gemini-3/','innovation-and-ai/models-and-research/gemini-models/gemini-3-1-pro/')
$groot='innovation-and-ai/models-and-research/gemini-models/'
$gpaths+=@('introducing-gemini-4-carbon','gemini-4-argon','introducing-gemini-4-hydrogen','introducing-gemini-4-neon')|ForEach-Object {$groot+$_+'/'}
foreach($p in $gpaths){
    try{$h=Read-Page ($google+$p);$v=[regex]::Match($h,'"datePublished":\s*"([^"]+)').Groups[1].Value
    $t=[DateTimeOffset]::Parse($v).UtcDateTime
    $label=[Net.WebUtility]::HtmlDecode([regex]::Match($h,'<title>(.*?)</title>','Singleline').Groups[1].Value.Trim())
    Add-Notice Gemini $label $t.ToString('yyyy-MM-dd') $t.ToString('yyyy-MM-ddTHH:mmZ') '官网文章 datePublished' ($google+$p)
    }catch{throw "Missing Gemini notice: $p"}
}
$anth='https://www.anthropic.com/'
$apaths='news/introducing-claude news/claude-2 news/claude-2-1 news/claude-3-family news/claude-3-5-sonnet news/claude-3-7-sonnet news/claude-4 news/claude-opus-4-1 news/claude-sonnet-4-5 news/claude-haiku-4-5 news/claude-opus-4-5 news/claude-opus-4-6 news/claude-sonnet-4-6 news/claude-opus-4-7 news/claude-opus-4-8 news/claude-fable-5-mythos-5 news/claude-sonnet-5 news/claude-opus-5 claude-opus-5-5 claude-sonnet-5-5 claude-haiku-5-5 claude-fable-and-mythos-5-2'.Split()
foreach($p in $apaths){
    $h=Read-Page ($anth+$p)
    $v=[regex]::Match($h,'"datePublished":\s*"(\d{4}-\d\d-\d\d)').Groups[1].Value
    if(!$v){$body=$h -replace '<script[\s\S]*?</script>',' ' -replace '<style[\s\S]*?</style>',' ' -replace '<[^>]+>',' ' -replace '\s+',' '
    $d=[regex]::Match($body,'(?:January|February|March|April|May|June|July|August|September|October|November|December) \d+, 20\d\d').Value
    if(!$d){Write-Warning "Missing date: $p";continue};$v=([datetime]::Parse($d,[cultureinfo]'en-US')).ToString('yyyy-MM-dd')}
    Add-Notice Anthropic ($p.Split('/')[-1]) $v '' '官网文章日期' ($anth+$p)
}
$ds='https://api-docs.deepseek.com/updates'
foreach($s in @('2024-09-05 V2.5','2024-12-26 V3','2025-03-24 V3-0324','2025-05-28 R1-0528','2025-08-21 V3.1','2025-09-22 V3.1-Terminus','2025-09-29 V3.2-Exp','2025-12-01 V3.2','2026-04-24 V4','2026-07-31 V4-Flash','2026-08-13 V4-Pro-GA','2026-08-21 V4-Flash-Vision-Exp','2026-09-10 V4.1-Flash','2026-10-17 V4.1-Flash-1017')){
    $d,$n=$s.Split();Add-Notice DeepSeek $n $d '' '官方 API 更新日期' $ds
}
Add-Notice DeepSeek R1 '2025-01-20' '2025-01-20T12:29Z' '官方账号公告帖' 'https://x.com/deepseek_ai/status/1881318130334814301'
foreach($s in @('2025-07-28 GLM-4.5','2025-09-30 GLM-4.6','2025-12-22 GLM-4.7','2026-02-12 GLM-5','2026-04-07 GLM-5.1','2026-06-16 GLM-5.2','2026-08-18 GLM-5.3','2026-08-26 GLM-5.3-Flash')){
    $d,$n=$s.Split();$url='https://docs.z.ai/release-notes/new-released'
    if($n -eq 'GLM-4.5'){$url='https://z.ai/blog/glm-4.5'}
    Add-Notice GLM $n $d '' '官方版本日期' $url
}
$mini='https://platform.minimax.io/docs/release-notes/models'
foreach($s in @('2025-01-15 Text-01/VL-01','2025-06-16 M1','2025-10-27 M2','2025-12-22 M2.1','2026-02-12 M2.5','2026-03-18 M2.7','2026-06-01 M3','2026-10-19 M3.1-Flash','2026-12-04 M4')){
    $d,$n=$s.Split();$url=$mini;$m='';$k='官方版本日期'
    switch($n){'M1'{$url='https://github.com/MiniMax-AI/MiniMax-M1'} 'M2.5'{$url='https://www.minimax.io/blog/minimax-m25'} 'M3'{$url='https://www.minimax.io/blog/minimax-m3';$m='2026-05-31T17:31Z'} 'M3.1-Flash'{$url='https://www.minimax.io/blog/minimax-m31f'} 'M4'{$url='https://www.minimax.io/blog/m4';$m='2026-12-04T12:00Z'}}
    if($m){$k='官网文章 datePublished'}
    Add-Notice MiniMax $n $d $m $k $url
}
$out='research/model-releases'
Add-Notice OpenAI 'GPT-4.5' '2025-02-27' '' '官网研究预览' 'https://openai.com/index/introducing-gpt-4-5/'
Add-Notice OpenAI 'o1 正式版 / ChatGPT Pro' '2024-12-05' '2024-12-05T10:30Z' '官方 RSS；非直播实测' 'https://openai.com/index/introducing-chatgpt-pro/'
Add-Notice OpenAI 'gpt-oss' '2025-08-05' '' '官网文章日期' 'https://openai.com/index/introducing-gpt-oss/'
Add-Notice DeepSeek 'V2' '2024-05-06' '' '官方仓库发布记录' 'https://github.com/deepseek-ai/DeepSeek-V2'
Add-Notice GLM 'GLM-4-9B 开放权重' '2024-06-05' '' '官方仓库发布记录' 'https://github.com/THUDM/GLM-4'
$posts=@(
    @('OpenAI','Introducing GPT-5','2025-08-07','2025-08-07T17:11Z','OpenAI','1953504357821165774'),
    @('GLM','GLM-5','2026-02-11','2026-02-11T17:33Z','Zai_org','2021638634739527773'),
    @('GLM','GLM-5.4','2026-11-23','2026-11-23T10:01Z','Zai_org','2124805514722771349'),
    @('Anthropic','claude-3-5-sonnet','2024-06-20','2024-06-20T14:03Z','AnthropicAI','1803790676988920098')
)
foreach($post in $posts){
    $maker,$model,$date,$utc,$account,$id=$post
    $rows.RemoveAll({param($r) $r.maker -eq $maker -and $r.model -eq $model})|Out-Null
    Add-Notice $maker $model $date $utc '官方账号具名公告帖' "https://x.com/$account/status/$id"
}
[void][IO.Directory]::CreateDirectory((Join-Path (Get-Location).Path $out))
$rows|Sort-Object {$_['date']},{$_['maker']}|ConvertTo-Json|Set-Content -LiteralPath "$out/notices.json" -Encoding utf8NoBOM
