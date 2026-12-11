# Dump text shapes (and lines/pictures) of given slides: name, type, position, size, font size, text.
param([string]$In, [int[]]$Slides)
$app = New-Object -ComObject PowerPoint.Application
$p = $app.Presentations.Open($In, $true, $false, $false)
function Flat($shapes) { foreach ($s in $shapes) { if ($s.Type -eq 6) { Flat $s.GroupItems } else { $s } } }
try {
  foreach ($i in $Slides) {
    "=== slide $i"
    foreach ($s in (Flat $p.Slides.Item($i).Shapes)) {
      $t = ''; $z = ''
      try { if ($s.HasTextFrame -and $s.TextFrame.HasText) { $t = $s.TextFrame.TextRange.Text -replace "[\r\v]", ' | '; $z = $s.TextFrame.TextRange.Font.Size; if ($t.Length -gt 70) { $t = $t.Substring(0, 70) } } } catch {}
      "{0,-28} t={1,2} L={2,4} T={3,4} W={4,4} H={5,4} sz={6} wrap={7} {8}" -f $s.Name, $s.Type, [int]$s.Left, [int]$s.Top, [int]$s.Width, [int]$s.Height, $z, $(try { $s.TextFrame.WordWrap } catch { '' }), $t
    }
  }
} finally { $p.Close(); $app.Quit() }
