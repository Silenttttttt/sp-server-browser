# Windows: adds a Start Menu shortcut "Standard Procedures Server Browser".
# Run with:  powershell -ExecutionPolicy Bypass -File install.ps1
$ErrorActionPreference = "Stop"
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$py = Get-Command pyw -ErrorAction SilentlyContinue
$pre = "-3 "
if (-not $py) { $py = Get-Command pythonw -ErrorAction SilentlyContinue; $pre = "" }
if (-not $py) { throw "Python 3 not found. Install it from https://www.python.org/downloads/ (tick 'Add python.exe to PATH')." }
$lnk = Join-Path ([Environment]::GetFolderPath("Programs")) "Standard Procedures Server Browser.lnk"
$s = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk)
$s.TargetPath = $py.Source
$s.Arguments = "$pre-I `"$dir\launch.py`""
$s.WorkingDirectory = $dir
$s.Description = "Browse Standard Procedures lobbies"
$s.Save()
Write-Host "Installed: Start Menu > Standard Procedures Server Browser (or double-click sp-browser.cmd)"
