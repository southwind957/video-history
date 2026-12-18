[CmdletBinding()]
param(
    [string]$Story = "",
    [string]$Output = "",
    [string]$ContactSheet = "",
    [string]$Cover = "",
    [string]$Gif = "",
    [int]$Workers = 4,
    [switch]$TtsOnly,
    [switch]$SkipQA,
    [switch]$SkipCover,
    [switch]$CoverOnly,
    [switch]$CheckEnvOnly,
    [switch]$MultiSeg,
    [switch]$SplitNarration,
    [switch]$NoTts,
    [switch]$SheetOnly,
    [ValidateSet("", "9:16", "3:4", "16:9")]
    [string]$CoverRatio = "",
    [int]$MaxBeats = 0
)

$ErrorActionPreference = "Stop"

# Project root is 4 levels up from .agents/skills/history-bio-local/scripts/render_local.ps1
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..\..")).Path

function Assert-DDrivePath {
    param([string]$PathValue, [string]$Label)
    if ([string]::IsNullOrWhiteSpace($PathValue)) { return }
    $full = [System.IO.Path]::GetFullPath($PathValue)
    if ($full -notmatch '^[Dd]:\\') {
        throw "Blocked non-D-drive path for $Label`: $full (only D:\ paths are allowed)."
    }
}

Assert-DDrivePath -PathValue $ProjectRoot -Label "ProjectRoot"

# Redirect all temp and cache directories strictly onto D:\ inside the project
$TmpDir = Join-Path $ProjectRoot ".tmp"
$UvCacheDir = Join-Path $ProjectRoot ".uv-cache"
$UvPythonDir = Join-Path $ProjectRoot ".uv-python"
$PipCacheDir = Join-Path $ProjectRoot ".pip-cache"

New-Item -ItemType Directory -Force -Path $TmpDir, $UvCacheDir, $UvPythonDir, $PipCacheDir | Out-Null

$env:TEMP = $TmpDir
$env:TMP = $TmpDir
$env:UV_CACHE_DIR = $UvCacheDir
$env:UV_PYTHON_INSTALL_DIR = $UvPythonDir
$env:PIP_CACHE_DIR = $PipCacheDir

$VenvScripts = Join-Path $ProjectRoot ".venv\Scripts"
$VenvPython = Join-Path $VenvScripts "python.exe"
$VenvFfmpeg = Join-Path $VenvScripts "ffmpeg.exe"
$VenvFfprobe = Join-Path $VenvScripts "ffprobe.exe"

$RenderScript = Join-Path $ProjectRoot ".agents\skills\history-bio-reel\.agents\skills\history-bio-reel\scripts\render_history.py"
$MultiSegScript = Join-Path $PSScriptRoot "render_multiseg.py"
$CoverScript = Join-Path $PSScriptRoot "render_cover.py"
$LocalPuppetsScript = Join-Path $PSScriptRoot "local_puppets.py"
$QaScript = Join-Path $ProjectRoot ".agents\skills\history-bio-reel\.agents\skills\history-bio-reel\scripts\qa_verify.py"

Push-Location $ProjectRoot
try {
    if (-not (Test-Path $VenvPython)) {
        Write-Host "[history-bio-local] .venv missing; syncing project with uv on D:..."
        & uv sync
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }

    if ((-not (Test-Path $VenvFfmpeg)) -or (-not (Test-Path $VenvFfprobe))) {
        Write-Host "[history-bio-local] Bootstrapping static ffmpeg/ffprobe into .venv\Scripts..."
        & uv run --no-sync python -c "import shutil, pathlib, static_ffmpeg; static_ffmpeg.add_paths(); s = pathlib.Path('.venv/Scripts'); [shutil.copy2(shutil.which(n), s / f'{n}.exe') for n in ('ffmpeg', 'ffprobe')]"
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }

    if ($CheckEnvOnly) {
        Write-Host "=== history-bio-local Environment Check ==="
        Write-Host "ProjectRoot    : $ProjectRoot"
        Write-Host "TEMP / TMP     : $env:TEMP"
        Write-Host "UV_CACHE_DIR   : $env:UV_CACHE_DIR"
        Write-Host "VenvPython     : $VenvPython (Exists=$(Test-Path $VenvPython))"
        Write-Host "VenvFfmpeg     : $VenvFfmpeg (Exists=$(Test-Path $VenvFfmpeg))"
        Write-Host "VenvFfprobe    : $VenvFfprobe (Exists=$(Test-Path $VenvFfprobe))"
        Write-Host "RenderScript       : $RenderScript (Exists=$(Test-Path $RenderScript))"
        Write-Host "MultiSegScript     : $MultiSegScript (Exists=$(Test-Path $MultiSegScript))"
        Write-Host "CoverScript        : $CoverScript (Exists=$(Test-Path $CoverScript))"
        Write-Host "LocalPuppetsScript : $LocalPuppetsScript (Exists=$(Test-Path $LocalPuppetsScript))"
        Write-Host "QaScript           : $QaScript (Exists=$(Test-Path $QaScript))"

        & uv run --no-sync python --version
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        $null = & uv run --no-sync ffmpeg -version
        if ($LASTEXITCODE -ne 0) { throw "ffmpeg check failed (exit $LASTEXITCODE)" }
        $null = & uv run --no-sync ffprobe -version
        if ($LASTEXITCODE -ne 0) { throw "ffprobe check failed (exit $LASTEXITCODE)" }
        Write-Host "RESULT: ENV OK (D-drive isolated, uv + ffmpeg/ffprobe ready)"
        return
    }

    if ([string]::IsNullOrWhiteSpace($Story)) {
        throw "Parameter -Story is required unless -CheckEnvOnly is specified."
    }

    $StoryFull = if ([System.IO.Path]::IsPathRooted($Story)) { $Story } else { Join-Path $ProjectRoot $Story }
    Assert-DDrivePath -PathValue $StoryFull -Label "Story"
    if (-not (Test-Path $StoryFull)) {
        throw "Story file not found: $StoryFull"
    }

    $Slug = Split-Path (Split-Path $StoryFull -Parent) -Leaf
    $Stem = [System.IO.Path]::GetFileNameWithoutExtension($StoryFull)
    if ([string]::IsNullOrWhiteSpace($Slug) -or $Slug -eq "stories") {
        $BaseName = $Stem
    } elseif ($Stem -eq "story") {
        $BaseName = $Slug
    } else {
        $BaseName = "${Slug}_${Stem}"
    }

    if ([string]::IsNullOrWhiteSpace($Output)) {
        $Output = Join-Path $ProjectRoot "out\$BaseName.mp4"
    } elseif (-not [System.IO.Path]::IsPathRooted($Output)) {
        $Output = Join-Path $ProjectRoot $Output
    }
    Assert-DDrivePath -PathValue $Output -Label "Output"

    if ([string]::IsNullOrWhiteSpace($ContactSheet)) {
        $ContactSheet = Join-Path $ProjectRoot "out\${BaseName}_sheet.jpg"
    } elseif (-not [System.IO.Path]::IsPathRooted($ContactSheet)) {
        $ContactSheet = Join-Path $ProjectRoot $ContactSheet
    }
    Assert-DDrivePath -PathValue $ContactSheet -Label "ContactSheet"

    if ([string]::IsNullOrWhiteSpace($Cover)) {
        $Cover = Join-Path $ProjectRoot "out\${BaseName}_cover.jpg"
    } elseif (-not [System.IO.Path]::IsPathRooted($Cover)) {
        $Cover = Join-Path $ProjectRoot $Cover
    }
    Assert-DDrivePath -PathValue $Cover -Label "Cover"

    if ($CoverOnly) {
        $coverArgs = @($CoverScript, "--story", $StoryFull, "--output", $Cover)
        if (-not [string]::IsNullOrWhiteSpace($CoverRatio)) { $coverArgs += @("--ratio", $CoverRatio) }
        $ratioDesc = if ([string]::IsNullOrWhiteSpace($CoverRatio)) { "default 9:16 1080x1920" } else { $CoverRatio }
        Write-Host "[history-bio-local] Generating mobile portrait cover image ($ratioDesc) via uv..."
        & uv run --no-sync python @coverArgs
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        return
    }

    $UseMultiSeg = $MultiSeg -or $SplitNarration -or $NoTts -or $SheetOnly -or ($MaxBeats -gt 0)
    $TargetScript = if ($UseMultiSeg) { $MultiSegScript } else { $RenderScript }

    $pyArgs = @($TargetScript, "--story", $StoryFull, "--workers", "$Workers")
    if ($UseMultiSeg) {
        if ($SplitNarration) { $pyArgs += "--split-narration" }
        if ($NoTts) { $pyArgs += "--no-tts" }
        if ($MaxBeats -gt 0) { $pyArgs += @("--max-beats", "$MaxBeats") }
        if ($SheetOnly) { $pyArgs += "--sheet-only"; $SkipQA = $true; $SkipCover = $true }
    }
    if ($TtsOnly) {
        $pyArgs += "--tts-only"
    } else {
        $pyArgs += @("--output", $Output, "--contact-sheet", $ContactSheet)
        if (-not [string]::IsNullOrWhiteSpace($Gif)) {
            $GifFull = if ([System.IO.Path]::IsPathRooted($Gif)) { $Gif } else { Join-Path $ProjectRoot $Gif }
            Assert-DDrivePath -PathValue $GifFull -Label "Gif"
            $pyArgs += @("--gif", $GifFull)
        }
    }

    Write-Host "[history-bio-local] Running renderer via uv (TEMP=$TmpDir, MultiSeg=$UseMultiSeg)..."
    & uv run --no-sync python @pyArgs
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    if ((-not $TtsOnly) -and (-not $SkipQA)) {
        Write-Host "[history-bio-local] Running qa_verify.py..."
        & uv run --no-sync python $QaScript $Output
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }

    if ((-not $TtsOnly) -and (-not $SkipCover)) {
        $coverArgs = @($CoverScript, "--story", $StoryFull, "--output", $Cover)
        if (-not [string]::IsNullOrWhiteSpace($CoverRatio)) { $coverArgs += @("--ratio", $CoverRatio) }
        $ratioDesc = if ([string]::IsNullOrWhiteSpace($CoverRatio)) { "default 9:16 1080x1920" } else { $CoverRatio }
        Write-Host "[history-bio-local] Generating mobile portrait cover image ($ratioDesc)..."
        & uv run --no-sync python @coverArgs
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }
}
finally {
    Pop-Location
    if (Test-Path $TmpDir) {
        Remove-Item -Recurse -Force $TmpDir -ErrorAction SilentlyContinue
    }
}
