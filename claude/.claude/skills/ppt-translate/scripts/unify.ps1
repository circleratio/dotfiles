# Unify title and lead-text sizes; shorten long titles; shrink individual leads only if they overflow.
# Usage: unify.ps1 -Orig orig.pptx -In in.pptx -Out out.pptx -Csv roles.csv [-Titles titles.json]
#   titles.json: {"<slide>": "shorter title", ...} for titles that do not fit the unified size
param([string]$Orig, [string]$In, [string]$Out, [string]$Csv, [string]$Titles)
$titleText = @{}
if ($Titles) { (Get-Content $Titles -Raw -Encoding UTF8 | ConvertFrom-Json).PSObject.Properties | ForEach-Object { $titleText[[int]$_.Name] = $_.Value } }
$titleSize = @{ 24 = 22; 26 = 22; 28 = 24 }
$leadSize = @{ 16 = 15; 17 = 15; 18 = 15; 19 = 15; 20 = 15; 24 = 21 }
$app = New-Object -ComObject PowerPoint.Application
$po = $app.Presentations.Open($Orig, $true, $false, $false)
$pt = $app.Presentations.Open($In, $false, $false, $false)
function Flat($shapes) { foreach ($s in $shapes) { if ($s.Type -eq 6) { Flat $s.GroupItems } else { $s } } }
function SetSize($s, $z) { foreach ($r in $s.TextFrame2.TextRange.Runs()) { $r.Font.Size = [single]$z } }
try {
  foreach ($x in (Import-Csv $Csv)) {
    $i = [int]$x.slide; $k = [int]$x.idx; $orig = [double]$x.orig
    $s = @(Flat $pt.Slides.Item($i).Shapes)[$k]; $o = @(Flat $po.Slides.Item($i).Shapes)[$k]
    $map = if ($x.role -eq 'title') { $titleSize } else { $leadSize }
    if (-not $map.ContainsKey([int]$orig)) { continue }
    $z = $map[[int]$orig]
    if ($x.role -eq 'title' -and $titleText.ContainsKey($i)) {
      $s.TextFrame2.TextRange.Paragraphs(1).Text = $titleText[$i]
    }
    SetSize $s $z
    $target = [Math]::Max($o.Height, $o.TextFrame2.TextRange.BoundHeight) + 1
    $n = 0
    while ($s.TextFrame2.TextRange.BoundHeight -gt $target -and $n -lt 10) { $z--; SetSize $s $z; $n++ }
    if ($n -gt 0) { "slide $i $($x.role): exception ${z}pt" }
  }
  $pt.SaveAs($Out)
} finally { $po.Close(); $pt.Close(); $app.Quit() }

