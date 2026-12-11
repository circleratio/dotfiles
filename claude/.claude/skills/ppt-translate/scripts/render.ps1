# Export slides to PNG with PowerPoint COM (no LibreOffice needed).
# Usage: render.ps1 -Deck deck.pptx -OutDir dir [-Prefix s] [-Slides 4,7]
param(
  [Parameter(Mandatory)] [string]$Deck,
  [Parameter(Mandatory)] [string]$OutDir,
  [string]$Prefix = "s",
  [int[]]$Slides
)
$Deck = (Resolve-Path $Deck).Path
New-Item -ItemType Directory -Force $OutDir | Out-Null
$OutDir = (Resolve-Path $OutDir).Path
$app = New-Object -ComObject PowerPoint.Application
$p = $app.Presentations.Open($Deck, $true, $false, $false)
try {
  if (-not $Slides) { $Slides = 1..$p.Slides.Count }
  foreach ($i in $Slides) {
    $f = Join-Path $OutDir "$Prefix-$i.png"
    $p.Slides.Item($i).Export($f, "PNG", 1280, 720)
    $f
  }
} finally {
  $p.Close(); $app.Quit()
}
