# Overlay an English note at the bottom of the picture area on slides whose images contain Japanese.
param([string]$In, [string]$Out, [string]$Json)
$notes = Get-Content $Json -Raw -Encoding UTF8 | ConvertFrom-Json
$app = New-Object -ComObject PowerPoint.Application
$p = $app.Presentations.Open($In, $false, $false, $false)
$SW = $p.PageSetup.SlideWidth
function Flat($shapes) { foreach ($s in $shapes) { if ($s.Type -eq 6) { Flat $s.GroupItems } else { $s } } }
try {
  foreach ($prop in $notes.PSObject.Properties) {
    $i = [int]$prop.Name; $sl = $p.Slides.Item($i)
    $pics = @(Flat $sl.Shapes | Where-Object { $_.Type -eq 13 -and $_.Width -gt 120 -and $_.Height -gt 80 -and $_.Left -lt $SW })
    if ($pics.Count -eq 0) { "slide ${i}: no picture"; continue }
    $l = ($pics | ForEach-Object { $_.Left } | Measure-Object -Minimum).Minimum
    $r = ($pics | ForEach-Object { $_.Left + $_.Width } | Measure-Object -Maximum).Maximum
    $b = ($pics | ForEach-Object { $_.Top + $_.Height } | Measure-Object -Maximum).Maximum
    $w = [Math]::Max(260, $r - $l); if ($l + $w -gt $SW - 4) { $l = $SW - 4 - $w }
    $tb = $sl.Shapes.AddTextbox(1, $l, $b - 40, $w, 40)
    $tb.Name = "EN note"
    $tf = $tb.TextFrame2; $tf.WordWrap = -1; $tf.AutoSize = 1
    $tf.MarginLeft = 4; $tf.MarginRight = 4; $tf.MarginTop = 2; $tf.MarginBottom = 2
    $tf.TextRange.Text = $prop.Value
    $tf.TextRange.Font.Size = 9; $tf.TextRange.Font.Name = "Arial"; $tf.TextRange.Font.Fill.ForeColor.RGB = 0x333333
    $tb.Fill.Visible = -1; $tb.Fill.ForeColor.RGB = 0xFFFFFF; $tb.Fill.Transparency = 0.08
    $tb.Line.Visible = -1; $tb.Line.ForeColor.RGB = 0x7A4A1F; $tb.Line.Weight = 0.75
    $tb.Top = $b - $tb.Height
    if ($tb.Top + $tb.Height -gt 508) { $tb.Top = 508 - $tb.Height }
    "slide ${i}: note L=$([int]$tb.Left) T=$([int]$tb.Top) W=$([int]$tb.Width) H=$([int]$tb.Height)"
  }
  $p.SaveAs($Out)
} finally { $p.Close(); $app.Quit() }
