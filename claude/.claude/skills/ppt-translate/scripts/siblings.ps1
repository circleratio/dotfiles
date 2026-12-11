# Within each slide, shapes of the same kind (same original font size, shape type and size)
# get the smallest current font size of their group.
param([string]$Orig, [string]$In, [string]$Out)
$app = New-Object -ComObject PowerPoint.Application
$po = $app.Presentations.Open($Orig, $true, $false, $false)
$pt = $app.Presentations.Open($In, $false, $false, $false)
function Flat($shapes) { foreach ($s in $shapes) { if ($s.Type -eq 6) { Flat $s.GroupItems } else { $s } } }
function Sizes($s) { @($s.TextFrame2.TextRange.Runs() | ForEach-Object { [double]$_.Font.Size } | Sort-Object -Unique) }
try {
  for ($i = 1; $i -le $pt.Slides.Count; $i++) {
    $os = @(Flat $po.Slides.Item($i).Shapes); $ts = @(Flat $pt.Slides.Item($i).Shapes)
    $groups = @{}
    for ($k = 0; $k -lt $ts.Count; $k++) {
      $s = $ts[$k]; $o = $os[$k]
      try { if (-not $s.HasTextFrame -or -not $s.TextFrame2.HasText) { continue } } catch { continue }
      try { if ($s.Type -eq 14 -and @(1, 3) -contains $s.PlaceholderFormat.Type) { continue } } catch {}
      $oz = @(Sizes $o); $cz = @(Sizes $s)
      if ($oz.Count -ne 1 -or $cz.Count -ne 1) { continue }
      $key = "{0}|{1}|{2}|{3}" -f $oz[0], $s.AutoShapeType, [math]::Round($o.Width / 6), [math]::Round($o.Height / 6)
      if (-not $groups.ContainsKey($key)) { $groups[$key] = @() }
      $groups[$key] += , @($s, $cz[0])
    }
    foreach ($g in $groups.Values) {
      if ($g.Count -lt 2) { continue }
      $min = ($g | ForEach-Object { $_[1] } | Measure-Object -Minimum).Minimum
      $max = ($g | ForEach-Object { $_[1] } | Measure-Object -Maximum).Maximum
      if ($min -eq $max) { continue }
      # Do not let one outlier drag the whole group down: floor at 75% of the largest
      $tgt = [Math]::Max($min, [Math]::Ceiling($max * 0.75))
      $ex = 0
      foreach ($m in $g) { if ($m[1] -gt $tgt) { $m[0].TextFrame2.TextRange.Font.Size = [single]$tgt } elseif ($m[1] -lt $tgt) { $ex++ } }
      "slide ${i}: $($g.Count) shapes '$($g[0][0].Name)'.. $max -> $tgt (exceptions $ex)"
    }
  }
  $pt.SaveAs($Out)
} finally { $po.Close(); $pt.Close(); $app.Quit() }
