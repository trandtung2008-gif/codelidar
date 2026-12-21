param(
    [Parameter(Mandatory = $true)][string]$InputFile,
    [string]$OutputDirectory = (Join-Path $PSScriptRoot '..\artifacts\plantuml_pdf'),
    [string]$PlantUmlJar = (Join-Path $env:USERPROFILE '.plantuml\1.2026.10\plantuml.jar')
)
$ErrorActionPreference = 'Stop'
$inputPath = (Resolve-Path -LiteralPath $InputFile).Path
if ([IO.Path]::GetExtension($inputPath) -notin @('.puml', '.plantuml', '.pu', '.wsd', '.iuml')) {
    throw 'Open and save a PlantUML file before running this task.'
}
if (-not (Test-Path -LiteralPath $PlantUmlJar)) { throw "Missing PlantUML jar: $PlantUmlJar" }
$javaPath = (Get-Command java -ErrorAction Stop).Source
$browserCandidates = @(
    (Join-Path $env:ProgramFiles 'Google\Chrome\Application\chrome.exe'),
    (Join-Path ${env:ProgramFiles(x86)} 'Microsoft\Edge\Application\msedge.exe'),
    (Join-Path $env:ProgramFiles 'Microsoft\Edge\Application\msedge.exe')
)
$browserPath = $browserCandidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $browserPath) { throw 'Chrome or Microsoft Edge is required for PDF export.' }
New-Item -ItemType Directory -Force -Path $OutputDirectory | Out-Null
$outputPath = (Resolve-Path -LiteralPath $OutputDirectory).Path
# Each run has its own temporary folder and browser profile; existing browser sessions are untouched.
$tempRoot = [IO.Path]::GetFullPath([IO.Path]::GetTempPath())
$workPath = Join-Path $tempRoot ('hamlo-plantuml-' + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $workPath | Out-Null
try {
    & $javaPath '-Djava.awt.headless=true' -jar $PlantUmlJar -charset UTF-8 -tsvg -o $workPath $inputPath
    if ($LASTEXITCODE -ne 0) { throw 'PlantUML rendering failed.' }
    $svgs = @(Get-ChildItem -LiteralPath $workPath -Filter '*.svg' -File)
    if (-not $svgs.Count) { throw 'PlantUML produced no SVG diagrams.' }
    foreach ($svg in $svgs) {
        $svgText = [IO.File]::ReadAllText($svg.FullName, [Text.Encoding]::UTF8)
        [xml]$xml = $svgText
        $viewBox = $xml.DocumentElement.GetAttribute('viewBox').Split(' ', [StringSplitOptions]::RemoveEmptyEntries)
        if ($viewBox.Length -ne 4) { throw 'SVG has no valid viewBox.' }
        $culture = [Globalization.CultureInfo]::InvariantCulture
        $width = [double]::Parse($viewBox[2], $culture)
        $height = [double]::Parse($viewBox[3], $culture)
        $pageWidth = ($width + 32).ToString($culture)
        $pageHeight = ($height + 32).ToString($culture)
        $bodySvg = $xml.DocumentElement.OuterXml
        $html = '<!doctype html><html><head><meta charset="utf-8"><style>' +
            "@page { size: ${pageWidth}px ${pageHeight}px; margin: 0; }" +
            'html,body { margin:0; padding:0; } body { padding:16px; } svg { display:block; }' +
            '</style></head><body>' + $bodySvg + '</body></html>'
        $htmlPath = Join-Path $workPath ($svg.BaseName + '.html')
        $temporaryPdf = Join-Path $workPath ($svg.BaseName + '.pdf')
        [IO.File]::WriteAllText($htmlPath, $html, [Text.UTF8Encoding]::new($false))
        $uri = ([Uri]$htmlPath).AbsoluteUri
        $profilePath = Join-Path $workPath 'browser-profile'
        $browserArgs = @('--headless=new', '--disable-gpu', '--disable-background-networking',
            '--no-first-run', '--no-default-browser-check', '--no-pdf-header-footer',
            "--user-data-dir=`"$profilePath`"", "--print-to-pdf=`"$temporaryPdf`"", "`"$uri`"")
        Write-Output "Renderer: $browserPath"
        $browserLog = Join-Path $workPath 'browser-error.txt'
        $process = Start-Process -FilePath $browserPath -ArgumentList $browserArgs -WindowStyle Hidden -PassThru -Wait -RedirectStandardError $browserLog
        if ($process.ExitCode -ne 0) { throw 'Browser PDF export failed.' }
        if (-not (Test-Path -LiteralPath $temporaryPdf)) {
            Write-Output (Get-Content -LiteralPath $browserLog -Raw)
            throw 'Browser produced no PDF.'
        }
        $pdfBytes = [IO.File]::ReadAllBytes($temporaryPdf)
        if ($pdfBytes.Length -lt 5 -or [Text.Encoding]::ASCII.GetString($pdfBytes, 0, 5) -ne '%PDF-') {
            throw 'Output is not a valid PDF file.'
        }
        $pdfPath = Join-Path $outputPath ($svg.BaseName + '.pdf')
        Copy-Item -LiteralPath $temporaryPdf -Destination $pdfPath -Force
        Copy-Item -LiteralPath $svg.FullName -Destination (Join-Path $outputPath $svg.Name) -Force
        Write-Output "PDF: $pdfPath"
    }
} finally {
    # Remove only this run's known temporary directory after checking its absolute boundary.
    $resolvedWork = [IO.Path]::GetFullPath($workPath)
    $safeRoot = $tempRoot.TrimEnd('\') + '\'
    if ($resolvedWork.StartsWith($safeRoot, [StringComparison]::OrdinalIgnoreCase) -and
        [IO.Path]::GetFileName($resolvedWork).StartsWith('hamlo-plantuml-')) {
        Remove-Item -LiteralPath $resolvedWork -Recurse -Force -ErrorAction SilentlyContinue
    }
}
