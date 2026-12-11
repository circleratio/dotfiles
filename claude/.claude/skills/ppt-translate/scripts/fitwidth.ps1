# Shrink translated text that grew much wider than the original or runs off the slide.
# Shrinking stops at 70% of the starting size; no-wrap boxes that still overflow get word wrap.
param([string]$Orig, [string]$In, [string]$Out, [double]$MinSize = 6, [double]$Grow = 1.25)
$app = New-Object -ComObject PowerPoint.Application
$po = $app.Presentations.Open($Orig, $true, $false, $false)
$pt = $app.Presentations.Open($In, $false, $false, $false)
$SW = $pt.PageSetup.SlideWidth
function Flat($shapes) { foreach ($s in $shapes) { if ($s.Type -eq 6) { Flat $s.GroupItems } else { $s } } }
function Bad($tf, $limit) {
  $r0 = $tf.TextRange
  ($r0.BoundWidth -gt $limit) -or ($r0.BoundLeft + $r0.BoundWidth -gt $script:right + 1) -or ($r0.BoundLeft -lt [Math]::Min(-1, $script:left - 1))
}
try {
  for ($i = 1; $i -le $pt.Slides.Count; $i++) {
    $os = @(Flat $po.Slides.Item($i).Shapes)
    $ts = @(Flat $pt.Slides.Item($i).Shapes)
    for ($k = 0; $k -lt $ts.Count; $k++) {
      $s = $ts[$k]; $o = $os[$k]
      try { if (-not $s.HasTextFrame -or -not $s.TextFrame2.HasText) { continue } } catch { continue }
      $tf = $s.TextFrame2
      if ($tf.Orientation -ne 1) { continue }
      if ($tf.TextRange.Text -eq $o.TextFrame2.TextRange.Text) { continue }
      $base = [Math]::Max($o.Width, $o.TextFrame2.TextRange.BoundWidth)
      $limit = $base * $Grow + 2
      $otr = $o.TextFrame2.TextRange
      $script:right = [Math]::Max($SW, $otr.BoundLeft + $otr.BoundWidth)
      # Wrapped text cannot leave its own box, so a box that already crossed the edge is not an overflow
      if ($tf.WordWrap -ne 0) { $script:right = [Math]::Max($script:right, $s.Left + $s.Width) }
      $script:left = [Math]::Min(0, $otr.BoundLeft)
      if (-not (Bad $tf $limit)) { continue }
      $floor = @{}
      foreach ($r in $tf.TextRange.Runs()) { $z = [double]$r.Font.Size; $floor[$r.Start] = [Math]::Max($MinSize, [Math]::Ceiling($z * 0.7)) }
      $n = 0
      while ((Bad $tf $limit) -and $n -lt 20) {
        $shrunk = $false
        foreach ($r in $tf.TextRange.Runs()) {
          $z = [math]::Floor([double]$r.Font.Size); $f = $floor[$r.Start]; if ($null -eq $f) { $f = $MinSize }
          if ($z - 1 -ge $f) { $r.Font.Size = [single]($z - 1); $shrunk = $true }
        }
        if (-not $shrunk) { break }
        $n++
      }
      $msg = "slide ${i} '$($s.Name)': -${n}pt"
      if ((Bad $tf $limit) -and $tf.WordWrap -eq 0) {
        $cx = $s.Left + $s.Width / 2
        $tf.AutoSize = 0; $tf.WordWrap = -1
        $w = [Math]::Min($limit, $SW - 4)
        $s.Width = $w
        $al = $tf.TextRange.ParagraphFormat.Alignment
        if ($al -eq 2) { $s.Left = $cx - $w / 2 }
        if ($s.Left + $s.Width -gt $SW - 2) { $s.Left = $SW - 2 - $s.Width }
        if ($s.Left -lt 2) { $s.Left = 2 }
        $msg += " +wrap"
      }
      if (Bad $tf $limit) { $msg += " STILL" }
      $msg
    }
  }
  $pt.SaveAs($Out)
} finally { $po.Close(); $pt.Close(); $app.Quit() }
