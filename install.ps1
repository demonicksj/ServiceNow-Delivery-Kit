# Installs the ServiceNow delivery skills, agents and bundle for the current user.
# Usage: .\install.ps1 [--home <dir>] [--uninstall]
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$script = Join-Path $here "tools\install_skills.py"
$py = Get-Command py -ErrorAction SilentlyContinue
if ($py) {
    & py -3 $script @args
} else {
    $python = Get-Command python -ErrorAction SilentlyContinue
    if (-not $python) {
        Write-Error "Python 3 not found. Install Python 3.10+ and re-run."
        exit 1
    }
    & python $script @args
}
exit $LASTEXITCODE
