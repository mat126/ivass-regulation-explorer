<#
.SYNOPSIS
    Publish the web app to a shared folder (e.g. a network share), with the page at the top level.

.DESCRIPTION
    1. git pull (fast-forward only) from origin, current branch, unless -NoPull.
    2. Copies web/ (without index.html) to <Destination>\Risorse\<Tool>\ through a temporary
       folder, so that nobody opens a half-copied version.
    3. Writes <Destination>\<Page>: the same index.html with its 9 relative paths pointing to
       Risorse\<Tool>\. The links inside the app are #anchors, so they stay on that page.
    4. With -Links, adds buttons to other pages of the same folder (e.g. a readme and another
       tool) in the toolbar, at the "shared-links" placeholder of index.html. Format:
       "Label|file.html;Label|file.html". Without -Links the page has no such buttons.
    5. Records the published commit in Risorse\<Tool>\published.json; if it has not changed,
       nothing is copied (use -Force to publish anyway).

    Folder layout produced:
        <Destination>\
            <Page>                    the page colleagues open
            Risorse\<Tool>\           css, js, assets, published.json

    Works with Windows PowerShell 5.1 and PowerShell 7.

.EXAMPLE
    powershell -NoProfile -ExecutionPolicy Bypass -File scripts\publish_local.ps1 `
        -Destination "\\server\share\Monitoraggio Normativo" -Tool ivass-normativa -Page "IVASS Normativa secondaria.html" `
        -Links "Leggimi|LEGGIMI.html;Other tool|Other tool.html"
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)] [string] $Destination,
    [string] $Tool = "ivass-normativa",
    [string] $Page = "IVASS Normativa secondaria.html",
    [string] $DataFile = "catalog_data.js",
    [string] $Links = "",
    [string] $RepoDir = "",
    [switch] $NoPull,
    [switch] $Force
)

$ErrorActionPreference = "Stop"
# Windows PowerShell 5.1 leaves $PSScriptRoot empty inside param(): resolve the default here
if (-not $RepoDir) { $RepoDir = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path) }
# ProviderPath: plain path (\\server\share\...), not "Microsoft.PowerShell.Core\FileSystem::..." as on UNC paths
$RepoDir = (Resolve-Path -LiteralPath $RepoDir).ProviderPath
$utf8 = New-Object System.Text.UTF8Encoding($false)

function Write-Step([string] $msg) { Write-Host ("[{0:HH:mm:ss}] {1}" -f (Get-Date), $msg) }

# ------------------------------------------------------------------ checks
$web = Join-Path $RepoDir "web"
$indexPath = Join-Path $web "index.html"
if (-not (Test-Path $indexPath)) { throw "web\index.html not found in $RepoDir" }
if (-not (Test-Path $Destination)) { throw "Destination not found or not reachable: $Destination" }
if ($Page -match '[&#%]') { throw "Avoid & # % in the page name: '$Page'" }

# -Links "Label|file.html;Label|file.html": buttons to other pages of the same folder
$navLinks = @()
foreach ($item in ($Links -split ';')) {
    if (-not $item.Trim()) { continue }
    $parts = $item -split '\|', 2
    if ($parts.Count -ne 2 -or -not $parts[0].Trim() -or -not $parts[1].Trim()) {
        throw "Invalid -Links item '$item': expected 'Label|file.html'"
    }
    $file = $parts[1].Trim()
    if ($file -match '[\\/:]' -or $file -notmatch '\.html?$') { throw "-Links: '$file' must be an .html file name in the same folder" }
    $navLinks += [pscustomobject]@{ Label = $parts[0].Trim(); File = $file }
}

# ------------------------------------------------------------------ 1. git pull
if (-not $NoPull) {
    $branch = & git -C $RepoDir rev-parse --abbrev-ref HEAD
    if ($LASTEXITCODE -ne 0 -or -not $branch) { throw "git cannot read the repository in $RepoDir" }
    $branch = "$branch".Trim()
    Write-Step "git pull origin $branch"
    & git -C $RepoDir pull --ff-only origin $branch
    if ($LASTEXITCODE -ne 0) { throw "git pull failed: resolve it in the repository, then run again" }
}
$commit = & git -C $RepoDir rev-parse HEAD
if ($LASTEXITCODE -ne 0 -or -not $commit) { throw "git cannot read the repository in $RepoDir" }
$commit = "$commit".Trim()

$resources = Join-Path $Destination "Risorse"
$target = Join-Path $resources $Tool
$stampPath = Join-Path $target "published.json"
$pagePath = Join-Path $Destination $Page

if ((Test-Path $stampPath) -and (Test-Path $pagePath) -and -not $Force) {
    $stamp = [System.IO.File]::ReadAllText($stampPath, $utf8) | ConvertFrom-Json
    if ($stamp.commit -eq $commit) {
        Write-Step "Already published (commit $($commit.Substring(0, 7))): nothing to do."
        exit 0
    }
}

# ------------------------------------------------------------------ 2. app files
if (-not (Test-Path $resources)) { New-Item -ItemType Directory -Path $resources | Out-Null }
$new = Join-Path $resources "$Tool.new"
$old = Join-Path $resources "$Tool.old"
foreach ($p in @($new, $old)) { if (Test-Path $p) { Remove-Item -Recurse -Force $p } }

Write-Step "Copying the app files"
New-Item -ItemType Directory -Path $new | Out-Null
Get-ChildItem -Path $web -Force | Where-Object { $_.Name -ne "index.html" } |
    ForEach-Object { Copy-Item -Path $_.FullName -Destination $new -Recurse -Force }
$data = Get-ChildItem -Path $new -Recurse -File | Where-Object { $_.Name -eq $DataFile }
if (-not $data) { throw "assets\data\$DataFile missing in the copy (run scripts/update.py first): nothing published" }

$info = [ordered]@{
    commit       = $commit
    published_at = (Get-Date).ToString("yyyy-MM-ddTHH:mm:ss")
    published_by = $env:USERNAME
}
[System.IO.File]::WriteAllText((Join-Path $new "published.json"), ($info | ConvertTo-Json), $utf8)

# swap: old version aside, new version in place (fallback: copy over if a file is locked)
try {
    if (Test-Path $target) { Rename-Item -Path $target -NewName "$Tool.old" }
    Rename-Item -Path $new -NewName $Tool
    if (Test-Path $old) { Remove-Item -Recurse -Force $old }
} catch {
    Write-Warning "Swap failed ($($_.Exception.Message)): copying over the current version"
    if (-not (Test-Path $target)) {
        if (Test-Path $old) { Rename-Item -Path $old -NewName $Tool } else { New-Item -ItemType Directory -Path $target | Out-Null }
    }
    Copy-Item -Path (Join-Path $new "*") -Destination $target -Recurse -Force
    Remove-Item -Recurse -Force $new
}

# ------------------------------------------------------------------ 3. top-level page
Write-Step "Writing '$Page'"
$html = [System.IO.File]::ReadAllText($indexPath, $utf8)
$prefix = "Risorse/$Tool/"
$pattern = '(?<attr>\b(?:src|href))="(?<path>(?:css|js|assets)/[^"]+)"'
$count = ([regex]::Matches($html, $pattern)).Count
$html = [regex]::Replace($html, $pattern, { param($m) '{0}="{1}{2}"' -f $m.Groups['attr'].Value, $prefix, $m.Groups['path'].Value })

# every remaining src/href must be an anchor, an absolute URL or already under Risorse/
$left = [regex]::Matches($html, '\b(?:src|href)="(?!#|https?:|mailto:|Risorse/)[^"]*"')
if ($count -eq 0 -or $left.Count -gt 0) {
    throw "Unexpected paths in web\index.html ($count rewritten, $($left.Count) left): page not written"
}

# buttons to the other pages (after the check above: these are the only relative links allowed)
if ($navLinks.Count -gt 0) {
    $placeholder = '<!--\s*shared-links[^>]*-->'
    if (-not [regex]::IsMatch($html, $placeholder)) { throw "Placeholder 'shared-links' not found in web\index.html: page not written" }
    $buttons = ($navLinks | ForEach-Object {
        if (-not (Test-Path -LiteralPath (Join-Path $Destination $_.File))) {
            Write-Warning "-Links: '$($_.File)' not found in $Destination (the button is added anyway)"
        }
        '<a class="tool" href="{0}">{1}</a>' -f [Uri]::EscapeDataString($_.File), [System.Net.WebUtility]::HtmlEncode($_.Label)
    }) -join "`n      "
    $html = [regex]::Replace($html, $placeholder, { param($m) $buttons })
    Write-Step "Links to: $(($navLinks | ForEach-Object { $_.File }) -join ', ')"
}

$tmpPage = "$pagePath.tmp"
[System.IO.File]::WriteAllText($tmpPage, $html, $utf8)
Move-Item -Path $tmpPage -Destination $pagePath -Force

Write-Step "Published commit $($commit.Substring(0, 7)) to $Destination ($count paths rewritten)"
