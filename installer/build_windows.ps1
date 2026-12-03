param([string]$Version = "")
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

function Invoke-Step([string]$Name, [scriptblock]$Block) {
    Write-Host "==> $Name"
    & $Block
    if ($LASTEXITCODE -ne 0) { throw "$Name failed (exit $LASTEXITCODE)" }
}

if (-not (Test-Path "build\venv\Scripts\python.exe")) {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        Invoke-Step "Create build environment" { py -3.12 -m venv build\venv }
    } else {
        Invoke-Step "Create build environment" { python -m venv build\venv }
    }
}
$Python = "$Root\build\venv\Scripts\python.exe"
if (-not $Version) { $Version = & $Python -c "import twenty; print(twenty.__version__)" }
Write-Host "Building Twenty Questions $Version for Windows"

Invoke-Step "Install Python packages" { & $Python -m pip install --upgrade pip; & $Python -m pip install -r requirements.txt pyinstaller }

Push-Location frontend
try {
    if (Test-Path package-lock.json) { Invoke-Step "Install page packages" { npm ci } } else { Invoke-Step "Install page packages" { npm install } }
    Invoke-Step "Build the page" { npm run generate }
} finally { Pop-Location }

Invoke-Step "Bundle the game" {
    & $Python -m PyInstaller installer\twenty.spec --noconfirm --clean --distpath build\pyinstaller\dist --workpath build\pyinstaller\work
}

$Iscc = (Get-Command iscc -ErrorAction SilentlyContinue).Source
if (-not $Iscc) { $Iscc = Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe" }
if (-not (Test-Path $Iscc)) { throw "Inno Setup 6 is not installed. Get it from https://jrsoftware.org/isdl.php" }
New-Item -ItemType Directory -Force dist | Out-Null
Invoke-Step "Make the installer" {
    & $Iscc "/DAppVersion=$Version" "/DSourceDir=$Root\build\pyinstaller\dist\TwentyQuestions" "/O$Root\dist" installer\windows\TwentyQuestions.iss
}

$Installer = "dist\TwentyQuestions-Setup-$Version.exe"
if (Select-String -Path $Installer -Pattern "sk-[A-Za-z0-9_-]{20,}" -Quiet) { throw "The installer contains something that looks like an API key." }
Write-Host "Done: $Installer"
