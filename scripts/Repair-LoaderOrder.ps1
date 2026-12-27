param([Parameter(Mandatory=$true)][string]$GameFolder,[switch]$Apply)
# Operates only on a user-supplied compatible local game copy. No downloaded game data.
$ErrorActionPreference='Stop'
$folder=(Resolve-Path -LiteralPath $GameFolder).Path
if(!(Test-Path -LiteralPath (Join-Path $folder 'Game.exe'))){throw 'Game.exe missing'}
$game=Join-Path $folder 'Game.rgss3a'
$backup=Join-Path $folder 'Game.rgss3a.original.bak'
$previous=Join-Path $folder 'Game.rgss3a.loader-before-order-fix.bak'
$expected='7300A583AFBF5227B634575DE83ABFB4C11D6E0105C6581755A4EA919C9D633B'
if((Get-FileHash -LiteralPath $backup).Hash -ne $expected){throw 'Pristine backup hash mismatch'}
$fixedHash='CD567D0ADF19F2BC90F69EE322AB9ED4A6B6E96DD323B215E7E0FCD8432D2182'
$current=(Get-FileHash -LiteralPath $game).Hash
if($current -eq $fixedHash){'Loader order already correct';return}
if($current -ne '095DE5BB14E0306C8934DF282EFDB1AA789F4A567926E52E315272BBE5EF9CC9'){throw 'Unsupported archive; unchanged'}
if(Get-Process Game -ErrorAction SilentlyContinue){throw 'Close the game before repairing'}
function Get-ScriptEntry([string]$file){
  $stream=[IO.File]::OpenRead($file)
  $br=[IO.BinaryReader]::new($stream)
  try {
    $header=$br.ReadBytes(8)
    if([BitConverter]::ToString($header) -ne '52-47-53-53-41-44-00-03'){throw 'Invalid RGSS3A header'}
    [uint32]$tableKey=([uint64]$br.ReadUInt32()*9+3) -band 4294967295L
    while($stream.Position -lt [Math]::Min($stream.Length,16777216)){
      $entry=$stream.Position
      [uint32]$off=$br.ReadUInt32() -bxor $tableKey
      if($off -eq 0){break}
      [uint32]$size=$br.ReadUInt32() -bxor $tableKey
      [uint32]$key=$br.ReadUInt32() -bxor $tableKey
      [uint32]$len=$br.ReadUInt32() -bxor $tableKey
      if($len -lt 1 -or $len -gt 4096 -or ([long]$off+$size) -gt $stream.Length){throw 'Invalid archive entry'}
      $name=$br.ReadBytes($len)
      for($i=0;$i -lt $name.Length;$i++){$name[$i]=$name[$i] -bxor (($tableKey -shr (8*($i%4))) -band 255)}
      $n=[Text.Encoding]::UTF8.GetString($name).Replace('\','/')
      if($n -ieq 'Data/Scripts.rvdata2'){
        if($size -lt 100 -or $size -gt 10000000){throw 'Unexpected script size'}
        $stream.Position=$off
        $data=$br.ReadBytes($size)
        if($data.Length -ne $size){throw 'Truncated scripts'}
        return @{Offset=[long]$off;Size=[int]$size;Key=$key;Entry=$entry;Data=$data}
      }
    }
    throw 'Scripts entry not found'
  } finally {$br.Dispose()}
}
function Xor-Body([byte[]]$bytes,[uint32]$key){
  [uint32]$k=$key
  for($i=0;$i -lt $bytes.Length;$i+=4){
    for($j=0;$j -lt 4 -and ($i+$j) -lt $bytes.Length;$j++){
      $bytes[$i+$j]=$bytes[$i+$j] -bxor (($k -shr (8*$j)) -band 255)
    }
    $k=([uint64]$k*7+3) -band 4294967295L
  }
}
function Read-MInt {
  [int]$v=$script:blob[$script:p];$script:p++
  if($v -eq 0){return 0}
  if($v -ge 5 -and $v -le 127){return ($v-5)}
  if($v -ge 128 -and $v -le 251){return ($v-256+5)}
  if($v -ge 1 -and $v -le 4){
    [long]$n=0
    for($i=0;$i -lt $v;$i++){$n=$n -bor ([long]$script:blob[$script:p] -shl (8*$i));$script:p++}
    return $n
  }
  if($v -ge 252){
    $bytes=256-$v;[long]$n=-1
    for($i=0;$i -lt $bytes;$i++){$mask=255L -shl (8*$i);$n=($n -band (-bnot $mask)) -bor ([long]$script:blob[$script:p] -shl (8*$i));$script:p++}
    return $n
  }
  throw 'Invalid Marshal integer'
}
function Skip-Bytes([long]$count){
  if($count -lt 0 -or ($script:p+$count) -gt $script:blob.Length){throw 'Marshal length out of range'}
  $script:p+=$count
}
function Skip-Value([int]$depth=0){
  if($depth -gt 40 -or $script:p -ge $script:blob.Length){throw 'Marshal nesting or bounds'}
  $tag=[char]$script:blob[$script:p];$script:p++
  switch -CaseSensitive ($tag){
    '0' {return}
    'T' {return}
    'F' {return}
    'i' {$null=Read-MInt;return}
    ':' {$script:symbols++;Skip-Bytes (Read-MInt);return}
    ';' {$script:refs.Add(@{Kind='symbol';Index=(Read-MInt)});return}
    '@' {$script:refs.Add(@{Kind='object';Index=(Read-MInt)});return}
    '"' {$script:objects++;Skip-Bytes (Read-MInt);return}
    'I' {Skip-Value ($depth+1);$n=Read-MInt;if($n -lt 0 -or $n -gt 100){throw 'IVAR count'};for($i=0;$i -lt $n;$i++){Skip-Value ($depth+1);Skip-Value ($depth+1)};return}
    '[' {$script:objects++;$n=Read-MInt;if($n -lt 0 -or $n -gt 10000){throw 'array count'};for($i=0;$i -lt $n;$i++){Skip-Value ($depth+1)};return}
    'l' {$script:objects++;Skip-Bytes 1;$n=Read-MInt;Skip-Bytes (2*$n);return}
    default {throw ("Unsupported Marshal tag {0} at {1}" -f $tag,($script:p-1))}
  }
}
function Parse-Entries([byte[]]$data){
  $script:blob=$data;$script:p=0;$script:symbols=0;$script:objects=0
  if($data[0] -ne 4 -or $data[1] -ne 8 -or $data[2] -ne 91){throw 'Unexpected marshal header'}
  $script:p=3;$n=Read-MInt;$script:objects=1
  if($n -lt 1 -or $n -gt 10000){throw 'Unexpected script count'}
  $out=[Collections.Generic.List[object]]::new()
  for($i=0;$i -lt $n;$i++){
    $start=$script:p;$sym=$script:symbols;$obj=$script:objects
    $script:refs=[Collections.Generic.List[object]]::new()
    if($data[$script:p] -ne 91){throw 'Script entry is not an array'}
    $script:p++;$script:objects++;$count=Read-MInt
    if($count -ne 3){throw 'Expected three fields in script entry'}
    Skip-Value
    $namePos=$script:p
    if($data[$namePos] -eq 73){$namePos++}
    if($data[$namePos] -ne 34){$name='(unresolved)'} else {
      $hold=$script:p;$script:p=$namePos+1;$len=Read-MInt
      if($len -lt 0 -or ($script:p+$len) -gt $data.Length){throw 'Invalid script name'}
      $name=[Text.Encoding]::UTF8.GetString($data,$script:p,$len);$script:p=$hold
    }
    Skip-Value;Skip-Value
    $out.Add(@{Index=$i;Name=$name;Start=$start;Length=($script:p-$start);Symbols=$sym;Objects=$obj;Refs=@($script:refs.ToArray())})
  }
  if($script:p -ne $data.Length){throw 'Trailing unexpected Marshal bytes'}
  return ,$out.ToArray()
}
$entry=Get-ScriptEntry $game
Xor-Body $entry.Data $entry.Key
$es=Parse-Entries $entry.Data
$main=@($es | Where-Object Name -ceq 'Main')
$loader=@($es | Where-Object Name -ceq 'BS_ModLoader')
if($main.Count -ne 1 -or $loader.Count -ne 1){throw 'Expected precisely one Main and one loader entry'}
$m=$main[0];$l=$loader[0]
if($l.Index -ne ($m.Index+1)){throw 'Unexpected loader order; stop'}
if(($m.Start+$m.Length) -ne $l.Start){throw 'Entries are not adjacent'}
foreach($e in @($m,$l)){
  foreach($r in $e.Refs){
    if(($r.Kind -eq 'symbol' -and $r.Index -ge $m.Symbols) -or ($r.Kind -eq 'object' -and $r.Index -ge $m.Objects)){throw 'Moving entry would invalidate a Marshal reference'}
  }
}
'Before: count=' + $es.Length + ' Main=' + $m.Index + ' loader=' + $l.Index
$fixed=[byte[]]$entry.Data.Clone()
[Array]::Copy($entry.Data,$l.Start,$fixed,$m.Start,$l.Length)
[Array]::Copy($entry.Data,$m.Start,$fixed,($m.Start+$l.Length),$m.Length)
$verify=Parse-Entries $fixed
if($verify[$m.Index].Name -cne 'BS_ModLoader' -or $verify[$l.Index].Name -cne 'Main' -or $verify.Length -ne $es.Length){throw 'Reorder verification failed'}
for($i=0;$i -lt $es.Length;$i++){if($i -ne $m.Index -and $i -ne $l.Index -and $es[$i].Name -cne $verify[$i].Name){throw 'Unexpected other script change'}}
'After: loader=' + $verify[$m.Index].Index + ' Main=' + $verify[$l.Index].Index
if(!$Apply){'Dry run passed, no archive changed';return}
if(Test-Path -LiteralPath $previous){throw 'Previous backup already exists'}
Copy-Item -LiteralPath $game -Destination $previous -ErrorAction Stop
if((Get-FileHash -LiteralPath $previous).Hash -ne (Get-FileHash -LiteralPath $game).Hash){throw 'Second backup mismatch'}
Xor-Body $fixed $entry.Key
$stream=[IO.File]::Open($game,[IO.FileMode]::Open,[IO.FileAccess]::Write,[IO.FileShare]::None)
try {$stream.Position=$entry.Offset;$stream.Write($fixed,0,$fixed.Length);$stream.Flush($true)} finally {$stream.Dispose()}
$readback=Get-ScriptEntry $game;Xor-Body $readback.Data $readback.Key;$result=Parse-Entries $readback.Data
if($result[$m.Index].Name -cne 'BS_ModLoader' -or $result[$l.Index].Name -cne 'Main'){throw 'Readback check failed'}
if((Get-FileHash -LiteralPath $backup).Hash -ne $expected){throw 'Pristine backup changed unexpectedly'}
if((Get-FileHash -LiteralPath $game).Hash -ne $fixedHash){throw 'Unexpected output hash; restore the pre-repair backup before launch'}
'Verified patched archive. Pristine backup unchanged.'
