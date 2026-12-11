# For no-wrap text whose original fitted inside its shape, shrink until it fits the shape width again.
param([string]$Orig, [string]$In, [string]$Out)
$app = New-Object -ComObject PowerPoint.Application
$po = $app.Presentations.Open($Orig, $true, $false, $false)
$pt = $app.Presentations.Open($In, $false, $false, $false)
function Flat($shapes) { foreach ($s in $shapes) { if ($s.Type -eq 6) { Flat $s.GroupItems } else { $s } } }
try {
  for ($i = 1; $i -le $pt.Slides.Count; $i++) {
    $os = @(Flat $po.Slides.Item($i).Shapes); $ts = @(Flat $pt.Slides.Item($i).Shapes)
    for ($k = 0; $k -lt $ts.Count; $k++) {
      $s = $ts[$k]; $o = $os[$k]
      try { if (-not $s.HasTextFrame -or -not $s.TextFrame2.HasText) { continue } } catch { continue }
      $tf = $s.TextFrame2
      if ($tf.Orientation -ne 1 -or $tf.WordWrap -ne 0) { continue }
      if ($tf.TextRange.Text -eq $o.TextFrame2.TextRange.Text) { continue }
      if ($o.TextFrame2.TextRange.BoundWidth -gt $o.Width + 2) { continue }
      $limit = $s.Width + 2
      if ($tf.TextRange.BoundWidth -le $limit) { continue }
      $floor = @{}
      foreach ($r in $tf.TextRange.Runs()) { $floor[$r.Start] = [Math]::Max(6, [Math]::Ceiling([double]$r.Font.Size * 0.6)) }
      $n = 0
      while ($tf.TextRange.BoundWidth -gt $limit -and $n -lt 20) {
        $shrunk = $false
        foreach ($r in $tf.TextRange.Runs()) {
          $z = [math]::Floor([double]$r.Font.Size); $f = $floor[$r.Start]; if ($null -eq $f) { $f = 6 }
          if ($z - 1 -ge $f) { $r.Font.Size = [single]($z - 1); $shrunk = $true }
        }
        if (-not $shrunk) { break }; $n++
      }
      "slide ${i} '$($s.Name)': -${n}pt$(if ($tf.TextRange.BoundWidth -gt $limit) {' STILL'})"
    }
  }
  $pt.SaveAs($Out)
} finally { $po.Close(); $pt.Close(); $app.Quit() }
