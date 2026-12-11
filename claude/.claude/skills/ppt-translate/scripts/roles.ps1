# Collect title and lead-text sizes (original vs current) per slide as CSV.
param([string]$Orig, [string]$In, [string]$Csv)
$app = New-Object -ComObject PowerPoint.Application
$po = $app.Presentations.Open($Orig, $true, $false, $false)
$pt = $app.Presentations.Open($In, $true, $false, $false)
$SW = $pt.PageSetup.SlideWidth; $SH = $pt.PageSetup.SlideHeight
function Flat($shapes) { foreach ($s in $shapes) { if ($s.Type -eq 6) { Flat $s.GroupItems } else { $s } } }
function MaxSize($s) { ($s.TextFrame2.TextRange.Runs() | ForEach-Object { $_.Font.Size } | Measure-Object -Maximum).Maximum }
$rows = @()
try {
  for ($i = 1; $i -le $pt.Slides.Count; $i++) {
    $os = @(Flat $po.Slides.Item($i).Shapes); $ts = @(Flat $pt.Slides.Item($i).Shapes)
    $title = -1; $lead = -1; $leadTop = 1e9
    for ($k = 0; $k -lt $ts.Count; $k++) {
      $s = $ts[$k]
      try { if (-not $s.HasTextFrame -or -not $s.TextFrame2.HasText) { continue } } catch { continue }
      $isTitle = $false
      try { if ($s.Type -eq 14 -and @(1, 3) -contains $s.PlaceholderFormat.Type) { $isTitle = $true } } catch {}
      if ($isTitle) { if ($title -lt 0) { $title = $k }; continue }
      if ($s.Top -gt 40 -and $s.Top -lt $SH * 0.3 -and $s.Width -gt $SW * 0.6 -and $s.Top -lt $leadTop) { $lead = $k; $leadTop = $s.Top }
    }
    foreach ($pair in @(@('title', $title), @('lead', $lead))) {
      $k = $pair[1]; if ($k -lt 0) { continue }
      $rows += [pscustomobject]@{ slide = $i; role = $pair[0]; idx = $k; name = $ts[$k].Name; orig = (MaxSize $os[$k]); cur = (MaxSize $ts[$k]) }
    }
  }
  $rows | Export-Csv -NoTypeInformation -Encoding UTF8 $Csv
} finally { $po.Close(); $pt.Close(); $app.Quit() }
