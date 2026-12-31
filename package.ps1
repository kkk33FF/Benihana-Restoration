param(
    [Parameter(Mandatory = $true)][string] $SharedDll,
    [string] $Output = (Join-Path $PSScriptRoot "dist")
)
$ErrorActionPreference = "Stop"
$shared = (Resolve-Path -LiteralPath $SharedDll).Path
$expected = "3B6A25C00DD40067C4D800829F25951374206C70B2A1DEF86D722169912D283B"
if ((Get-FileHash -LiteralPath $shared).Hash -ne $expected) {
    throw "Unexpected VNTextPatch.Shared.dll version. Check README.md."
}
$compiler = Join-Path $env:SystemRoot "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
$work = Join-Path $PSScriptRoot "build"
$runtime = Join-Path $work "runtime"
New-Item -ItemType Directory -Path $runtime -Force | Out-Null
Copy-Item -LiteralPath $shared -Destination "$runtime/VNTextPatch.Shared.dll"
Push-Location $PSScriptRoot
try {
    & $compiler /nologo /optimize+ /target:exe "/out:$runtime/Reader.exe" "/reference:$shared" reader.cs
    if ($LASTEXITCODE) { throw "Reader build failed" }
    python make_icon.py
    if ($LASTEXITCODE) { throw "Icon build failed" }
    $options = @(
        "--noconfirm", "--clean", "--onefile", "--windowed", "--noupx",
        "--name", "BenihanaRestorer", "--icon", "flower.ico", "--version-file", "version.txt",
        "--distpath", $Output, "--add-data", "flower.ico:.", "--add-data", "LICENSE:.",
        "--add-data", "THIRD_PARTY_NOTICES.txt:.", "--add-data", "build/runtime/Reader.exe:runtime",
        "--add-data", "build/runtime/VNTextPatch.Shared.dll:runtime",
        "--collect-data", "UnityPy", "--collect-data", "archspec"
    )
    foreach ($item in "extract","assets","build","insert","stage","verify","_cffi_backend") {
        $options += @("--hidden-import", $item)
    }
    foreach ($item in "numpy","fmod_toolkit","pyfmodex","matplotlib","IPython","pandas","scipy","torch","pytest","PyQt5","PySide6") {
        $options += @("--exclude-module", $item)
    }
    python -m PyInstaller @options main.py
    if ($LASTEXITCODE) { throw "Packaging failed" }
} finally {
    Pop-Location
}
