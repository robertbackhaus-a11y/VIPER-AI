<#
.SYNOPSIS
    Builds the VIPER-AI Windows installer (VIPER-AI-Setup-v<version>.exe) and its SHA256 checksum.

.DESCRIPTION
    1. Wheel: uv builds the VIPER-AI wheel from the repository (pure Python, the same package as pip install).
    2. Runtime: a copy of the CPython 3.12 installation given by -PythonHome (no site-packages, no test suite, no Tcl/Tk),
       with precompiled standard library.
    3. Environment: a relocatable .venv from that runtime (uv venv --relocatable, so the console commands such as
       viper-ai.exe and viper-ai-start.exe work in any installation folder) with the wheel, the extra "web" and all
       dependencies; an import check confirms the version and the web front end.
    4. LICENSE (Apache-2.0) and THIRD-PARTY-NOTICES.txt (installer\third_party_notices.py) are staged.
    5. Inno Setup compiles installer\viper-ai.iss into <OutputDir>\VIPER-AI-Setup-v<version>.exe.
    6. SHA256SUMS.txt beside the installer. The build writes only these two files to the output folder.

    Build machine: CPython 3.12 x64, uv and Inno Setup 6. The end user needs none of them.

.EXAMPLE
    .\installer\build-installer.ps1
    .\installer\build-installer.ps1 -PythonHome "C:\Python312" -OutputDir "D:\out"
#>
[CmdletBinding()]
param(
    [string]$PythonHome = "",
    [string]$OutputDir = "",
    [string]$Iscc = ""
)

$ErrorActionPreference = "Stop"
$installerDir = $PSScriptRoot
$repo = Split-Path -Parent $installerDir
$build = Join-Path $installerDir "build"
$stage = Join-Path $build "stage"
if (-not $OutputDir) { $OutputDir = Join-Path $repo "dist\installer" }

function Step([string]$text) { Write-Host ""; Write-Host "== $text" -ForegroundColor Cyan }
function Invoke-Checked([string]$exe, [string[]]$arguments) {
    & $exe @arguments
    if ($LASTEXITCODE -ne 0) { throw "Command failed ($LASTEXITCODE): $exe $($arguments -join ' ')" }
}

# --- Tools -------------------------------------------------------------------------------------
Step "Tools"
$uv = (Get-Command uv -ErrorAction SilentlyContinue).Source
if (-not $uv) { throw "uv was not found on PATH." }
if (-not $PythonHome) {
    $found = & $uv python find 3.12 --system 2>$null
    if ($LASTEXITCODE -ne 0 -or -not $found) { throw "No CPython 3.12 found; pass -PythonHome." }
    $PythonHome = Split-Path -Parent $found
}
$basePython = Join-Path $PythonHome "python.exe"
if (-not (Test-Path -LiteralPath $basePython)) { throw "python.exe not found in $PythonHome" }
$pythonVersion = (& $basePython -c "import sys; print('.'.join(map(str, sys.version_info[:3])))").Trim()
if (-not $pythonVersion.StartsWith("3.12.")) { throw "CPython 3.12 required, found $pythonVersion in $PythonHome" }
$isVenv = (& $basePython -c "import sys; print(sys.prefix != sys.base_prefix)").Trim()
if ($isVenv -eq "True") { throw "-PythonHome must be a Python installation, not a virtual environment." }
if (-not $Iscc) {
    $candidates = @(
        $env:ISCC,
        (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe"),
        (Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"),
        (Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe")
    ) | Where-Object { $_ -and (Test-Path -LiteralPath $_) }
    $Iscc = $candidates | Select-Object -First 1
}
if (-not $Iscc) { throw "Inno Setup 6 (ISCC.exe) not found; install it or pass -Iscc." }
$version = (& $basePython -c "import pathlib, re; print(re.search(r'__version__ = .([0-9a-z.]+).', pathlib.Path(r'$repo\viper_ai\__init__.py').read_text(encoding='utf-8')).group(1))").Trim()
Write-Host "  Version : $version"
Write-Host "  Python  : $pythonVersion ($PythonHome)"
Write-Host "  uv      : $uv"
Write-Host "  ISCC    : $Iscc"
Write-Host "  Output  : $OutputDir"

# --- Clean -------------------------------------------------------------------------------------
Step "Clean build directory"
if (Test-Path -LiteralPath $build) { Remove-Item -LiteralPath $build -Recurse -Force }
New-Item -ItemType Directory -Force -Path $stage, $OutputDir | Out-Null

# --- 1. Wheel ----------------------------------------------------------------------------------
Step "Wheel"
$wheelDir = Join-Path $build "wheel"
Invoke-Checked $uv @("build", "--wheel", "--python", $basePython, "--out-dir", $wheelDir, $repo)
$wheel = Get-ChildItem -LiteralPath $wheelDir -Filter "viper_ai-$version-py3-none-any.whl" | Select-Object -First 1
if (-not $wheel) { throw "Wheel viper_ai-$version-py3-none-any.whl was not produced." }
Write-Host "  $($wheel.Name)"

# --- 2. Runtime --------------------------------------------------------------------------------
Step "Python runtime $pythonVersion"
$runtime = Join-Path $stage "runtime"
# Full paths: robocopy matches a bare /XD name in every subfolder (Lib\venv\scripts must stay).
$excludeDirs = @("__pycache__") + @("Scripts", "Doc", "tcl", "include", "libs", "Lib\site-packages", "Lib\test",
    "Lib\idlelib", "Lib\tkinter", "Lib\turtledemo", "Lib\ensurepip" | ForEach-Object { Join-Path $PythonHome $_ })
& robocopy $PythonHome $runtime /E /NFL /NDL /NJH /NJS /NP /XD @excludeDirs /XF "*.pyc" "_tkinter.pyd" "tcl86t.dll" "tk86t.dll" "NEWS.txt" | Out-Null
if ($LASTEXITCODE -ge 8) { throw "robocopy failed ($LASTEXITCODE)" }
New-Item -ItemType Directory -Force -Path (Join-Path $runtime "Lib\site-packages") | Out-Null
$runtimePython = Join-Path $runtime "python.exe"

# --- 3. Environment ----------------------------------------------------------------------------
Step "Relocatable virtual environment and dependencies"
$venv = Join-Path $stage ".venv"
Invoke-Checked $uv @("venv", "--relocatable", "--python", $runtimePython, $venv)
$venvPython = Join-Path $venv "Scripts\python.exe"
Invoke-Checked $uv @("pip", "install", "--python", $venvPython, "--link-mode", "copy", "--compile-bytecode", "$($wheel.FullName)[web]")
Invoke-Checked $uv @("pip", "check", "--python", $venvPython)
Invoke-Checked $venvPython @("-I", "-c", @"
import pathlib, viper_ai, viper_ai.web.app, viper_ai.cli
assert viper_ai.__version__ == '$version', viper_ai.__version__
assert (pathlib.Path(viper_ai.__file__).parent / 'app' / 'portfolio_construction.py').is_file()
print('  import check OK, version', viper_ai.__version__)
"@)

# --- 4. License and notices --------------------------------------------------------------------
Step "License and third-party notices"
$license = ([IO.File]::ReadAllText((Join-Path $repo "LICENSE")) -replace "`r`n", "`n") -replace "`n", "`r`n"
[IO.File]::WriteAllText((Join-Path $stage "LICENSE.txt"), $license, [Text.UTF8Encoding]::new($false))
Invoke-Checked $venvPython @("-I", (Join-Path $installerDir "third_party_notices.py"), $runtime, (Join-Path $stage "THIRD-PARTY-NOTICES.txt"))
Step "Precompile runtime standard library"
& $runtimePython -m compileall -q -j 0 -x "lib2to3[/\\]tests" (Join-Path $runtime "Lib") | Out-Null
# pyvenv.cfg is written by the installer for its folder.
Remove-Item -LiteralPath (Join-Path $venv "pyvenv.cfg") -Force

# --- 5. Inno Setup -----------------------------------------------------------------------------
Step "Inno Setup"
Invoke-Checked $Iscc @("/Q", "/DAppVersion=$version", "/DPythonVersion=$pythonVersion", "/DStageDir=$stage",
                       "/DOutputDir=$OutputDir", (Join-Path $installerDir "viper-ai.iss"))
$setup = Join-Path $OutputDir "VIPER-AI-Setup-v$version.exe"
if (-not (Test-Path -LiteralPath $setup)) { throw "Installer was not produced: $setup" }

# --- 6. SHA256 ---------------------------------------------------------------------------------
Step "SHA256"
$hash = (Get-FileHash -LiteralPath $setup -Algorithm SHA256).Hash.ToLowerInvariant()
$line = "$hash  $(Split-Path -Leaf $setup)"
Set-Content -LiteralPath (Join-Path $OutputDir "SHA256SUMS.txt") -Value $line -Encoding ascii
Write-Host "  $line"
$size = [math]::Round((Get-Item -LiteralPath $setup).Length / 1MB, 1)
Write-Host ""
Write-Host "Installer: $setup ($size MB)" -ForegroundColor Green
