# Dump the effective formatting of every text run (PowerPoint COM) to JSON.
# Values are what PowerPoint actually renders (theme fonts and inheritance resolved).
# Usage: format_dump.ps1 -Deck deck.pptx -Out format.json
param(
  [Parameter(Mandatory)] [string]$Deck,
  [Parameter(Mandatory)] [string]$Out
)
$Deck = (Resolve-Path $Deck).Path
$Out = [IO.Path]::GetFullPath($Out)
$app = New-Object -ComObject PowerPoint.Application
$p = $app.Presentations.Open($Deck, $true, $false, $false)
function Flat($shapes) { foreach ($s in $shapes) { if ($s.Type -eq 6) { Flat $s.GroupItems } else { $s } } }
function Hex($bgr) { $b = [int]$bgr; '{0:X2}{1:X2}{2:X2}' -f ($b -band 0xFF), (($b -shr 8) -band 0xFF), (($b -shr 16) -band 0xFF) }
$rows = New-Object System.Collections.ArrayList
function Dump($where, $shapes) {
  foreach ($s in (Flat $shapes)) {
    if (-not ($s.HasTextFrame -and $s.TextFrame2.HasText)) { continue }
    $phType = $null
    try { if ($s.Type -eq 14) { $phType = [int]$s.PlaceholderFormat.Type } } catch {}
    $tf = $s.TextFrame2
    $pi = 0
    foreach ($para in $tf.TextRange.Paragraphs()) {
      $pi++
      foreach ($r in $para.Runs()) {
        if ($r.Text.Trim() -eq "") { continue }
        $f = $r.Font
        [void]$rows.Add([ordered]@{
          where = $where; shape = $s.Name; phType = $phType
          left = [math]::Round($s.Left, 1); top = [math]::Round($s.Top, 1)
          width = [math]::Round($s.Width, 1); height = [math]::Round($s.Height, 1)
          anchor = [int]$tf.VerticalAnchor; orientation = [int]$tf.Orientation
          para = $pi; text = $r.Text.Substring(0, [math]::Min(40, $r.Text.Length))
          latin = $f.Name; ea = $f.NameFarEast; size = [double]$f.Size; bold = [int]$f.Bold
          color = (Hex $f.Fill.ForeColor.RGB); shadow = [int]$f.Shadow.Visible
          align = [int]$para.ParagraphFormat.Alignment; spaceWithin = [double]$para.ParagraphFormat.SpaceWithin
        })
      }
    }
  }
}
try {
  for ($i = 1; $i -le $p.Slides.Count; $i++) { Dump "slide$i" $p.Slides.Item($i).Shapes }
  Dump "master" $p.SlideMaster.Shapes
  $rows | ConvertTo-Json -Depth 3 | Out-File -Encoding utf8 $Out
  "$($rows.Count) runs -> $Out"
} finally {
  $p.Close(); $app.Quit()
}
