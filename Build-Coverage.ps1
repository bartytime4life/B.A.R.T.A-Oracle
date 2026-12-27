param(
  [Parameter(Mandatory=$true)][string]$Archive,
  [Parameter(Mandatory=$true)][string]$Destination,
  [switch]$Fetch
)
$ErrorActionPreference = 'Stop'
$arguments = @((Join-Path $PSScriptRoot 'coverage_lab.py'), '--archive', $Archive, '--create', $Destination)
if ($Fetch) { $arguments += '--fetch' }
python @arguments
if ($LASTEXITCODE -ne 0) { throw 'Coverage build failed' }
python (Join-Path $PSScriptRoot 'coverage_check.py') $Destination
if ($LASTEXITCODE -ne 0) { throw 'Coverage verification failed' }
