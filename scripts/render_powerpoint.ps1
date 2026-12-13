param(
    [Parameter(Mandatory=$true)][string]$Deck,
    [Parameter(Mandatory=$true)][string]$Pdf
)

$ErrorActionPreference = 'Stop'
$openedAlready = $null -ne (Get-Process -Name POWERPNT -ErrorAction SilentlyContinue | Select-Object -First 1)
$application = New-Object -ComObject PowerPoint.Application
$presentation = $null
try {
    $presentation = $application.Presentations.Open($Deck, -1, 0, 0)
    $presentation.SaveAs($Pdf, 32)
    Write-Output "PowerPoint $($application.Version)"
} finally {
    if ($null -ne $presentation) { $presentation.Close() }
    if (-not $openedAlready -and $application.Presentations.Count -eq 0) { $application.Quit() }
}
