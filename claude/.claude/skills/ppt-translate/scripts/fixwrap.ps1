# Shrink text in shapes whose lines break in the middle of a word.
param([string]$In, [string]$Out, [int]$Floor = 6)
$app = New-Object -ComObject PowerPoint.Application
$p = $app.Presentations.Open($In, $false, $false, $false)
function Flat($shapes) { foreach ($s in $shapes) { if ($s.Type -eq 6) { Flat $s.GroupItems } else { $s } } }
function HasMidBreak($tr) {
  $n = $tr.Lines().Count
  for ($i = 1; $i -lt $n; $i++) {
    $a = $tr.Lines($i, 1).Text; $b = $tr.Lines($i + 1, 1).Text
    if ($a.Length -eq 0 -or $b.Length -eq 0) { continue }
    if ($a -match '[\r\n\v]$') { continue }
    if ($a[-1] -match '[A-Za-z0-9]' -and $b[0] -match '[a-z0-9]') { return $true }
  }
  return $false
}
foreach ($sl in $p.Slides) {
  foreach ($s in (Flat $sl.Shapes)) {
    try { if (-not $s.HasTextFrame -or -not $s.TextFrame.HasText) { continue } } catch { continue }
    $tr = $s.TextFrame.TextRange
    if (-not (HasMidBreak $tr)) { continue }
    $orig = $tr.Font.Size
    $steps = 0
    while ((HasMidBreak $tr) -and $steps -lt 12) {
      $changed = $false
      foreach ($r in $tr.Runs()) { if ($r.Font.Size -gt $Floor) { $r.Font.Size = [math]::Floor($r.Font.Size) - 1; $changed = $true } }
      if (-not $changed) { break }
      $steps++
    }
    "slide $($sl.SlideIndex) '$($s.Name)': -$steps pt$(if (HasMidBreak $tr) {' STILL BROKEN'})"
  }
}
$p.SaveAs($Out); $p.Close(); $app.Quit()
