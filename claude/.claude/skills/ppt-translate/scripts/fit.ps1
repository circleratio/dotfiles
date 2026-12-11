# Shrink translated text until it fits the original shape height (PowerPoint COM).
# Shapes are matched by index between the original and translated decks,
# so the slide structure must be unchanged.
# Sizes are first floored to whole points and then reduced 1pt at a time,
# so the result never contains fractional sizes such as 20.5pt.
# Usage: fit.ps1 -Orig orig.pptx -In translated.pptx -Out fitted.pptx [-Step 1] [-MinSize 7]
param(
  [Parameter(Mandatory)] [string]$Orig,
  [Parameter(Mandatory)] [string]$In,
  [Parameter(Mandatory)] [string]$Out,
  [double]$Step = 1,
  [double]$MinSize = 7
)
$Orig = (Resolve-Path $Orig).Path; $In = (Resolve-Path $In).Path
$Out = [IO.Path]::GetFullPath($Out)
$app = New-Object -ComObject PowerPoint.Application
$po = $app.Presentations.Open($Orig, $true, $false, $false)
$pt = $app.Presentations.Open($In, $false, $false, $false)
function Flat($shapes) { foreach ($s in $shapes) { if ($s.Type -eq 6) { Flat $s.GroupItems } else { $s } } }
try {
  for ($i = 1; $i -le $pt.Slides.Count; $i++) {
    $os = @(Flat $po.Slides.Item($i).Shapes)
    $ts = @(Flat $pt.Slides.Item($i).Shapes)
    for ($k = 0; $k -lt $ts.Count; $k++) {
      $s = $ts[$k]; $o = $os[$k]
      if (-not $s.HasTextFrame) { continue }
      $tf = $s.TextFrame2
      if (-not $tf.HasText) { continue }
      if ($tf.Orientation -ne 1) { continue }  # horizontal text only
      if ($tf.TextRange.Text -eq $o.TextFrame2.TextRange.Text) { continue }  # untranslated
      $target = [Math]::Max($o.Height, $o.TextFrame2.TextRange.BoundHeight) + 1
      # Shape-to-fit boxes would grow into neighbours; pin them to the original size
      if ($tf.AutoSize -eq 1) { $tf.AutoSize = 0; $s.Height = $o.Height }
      foreach ($r in $tf.TextRange.Runs()) {
        $z = [double]$r.Font.Size
        if ($z -ne [math]::Floor($z)) { $r.Font.Size = [single][math]::Floor($z) }
      }
      $n = 0
      while (($tf.TextRange.BoundHeight -gt $target) -and $n -lt 40) {
        $shrunk = $false
        foreach ($r in $tf.TextRange.Runs()) {
          if ($r.Font.Size - $Step -ge $MinSize) { $r.Font.Size = [single]($r.Font.Size - $Step); $shrunk = $true }
        }
        if (-not $shrunk) { "WARN slide ${i} '$($s.Name)': still overflows at min size"; break }
        $n++
      }
      if ($n -gt 0) { "slide ${i} '$($s.Name)': -$($n * $Step)pt" }
    }
  }
  $pt.SaveAs($Out)
} finally {
  $po.Close(); $pt.Close(); $app.Quit()
}
