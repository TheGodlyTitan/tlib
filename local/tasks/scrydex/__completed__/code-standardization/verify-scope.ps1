[CmdletBinding()]
param(
    [Parameter(Mandatory)][string[]]$Phase,
    [Parameter(Mandatory)][ValidatePattern('^[0-9a-fA-F]{7,40}$')][string]$Start,
    [Parameter(Mandatory)][string]$PrimaryRoot,
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
$repoRoot = (Get-Location).ProviderPath
$primary = (Resolve-Path -LiteralPath $PrimaryRoot).ProviderPath
$python = Join-Path $primary '.venv/Scripts/python.exe'
$selector = Join-Path $primary '.agents/skills/dev-workflow/scripts/check_proposal.py'
$proposal = Join-Path $primary '.local/branches/code-standardization/proposal.md'
$git = (Get-Command git -CommandType Application | Select-Object -First 1).Source

function Get-GitOutput {
    & $git -c core.safecrlf=false -c "safe.directory=$($repoRoot.Replace('\', '/'))" @args
    if ($LASTEXITCODE -ne 0) { throw "Git failed ($LASTEXITCODE): $args" }
}

function Get-PhaseScope {
    param([string]$Id)

    if ($Id -cnotmatch '^\d+[a-z]$') { throw "Invalid implementation phase ID: $Id" }
    $brief = (& $python $selector --phase $Id $proposal) -join "`n"
    if ($LASTEXITCODE -ne 0) { throw "Phase selector failed for $Id" }
    $selected = [regex]::Match(
        $brief,
        '(?ms)^### Phase ' + [regex]::Escape($Id) + ' .+?^\x60\x60\x60powershell\n(?<lines>.*?)^\x60\x60\x60[ \t]*$'
    )
    if (-not $selected.Success) { throw "Missing assignment block for phase $Id" }

    $values = @{}
    foreach ($line in ($selected.Groups['lines'].Value.TrimEnd() -split "`n")) {
        if ($line -cnotmatch '^\$(paths|exclude|expected|mode|module|suite) = (.+)$') {
            throw "Unsupported assignment in phase $Id"
        }
        $name = $Matches[1]
        $value = $Matches[2]
        if ($values.ContainsKey($name)) { throw "Duplicate assignment in phase ${Id}: $name" }
        switch ($name) {
            'expected' {
                if ($value -cnotmatch '^[1-9][0-9]*$') { throw "Invalid count in phase $Id" }
                $values[$name] = [int]$value
            }
            'mode' {
                if ($value -cnotmatch "^'(review|table)'$") { throw "Invalid mode in phase $Id" }
                $values[$name] = $Matches[1]
            }
            'module' {
                if ($value -cnotmatch "^'(scrydex(?:\.[a-zA-Z_][a-zA-Z_0-9]*)*)'$") {
                    throw "Invalid module in phase $Id"
                }
                $values[$name] = $Matches[1]
            }
            default {
                $pathPattern = "'(?:src/scrydex|tests/unit)(?:/[a-zA-Z0-9_.-]+)*'"
                if ($value -cnotmatch ('^@\((?:' + $pathPattern + '(?:, ' + $pathPattern + ')*)?\)$')) {
                    throw "Invalid path array in phase ${Id}: $name"
                }
                $items = @([regex]::Matches($value, $pathPattern) | ForEach-Object { $_.Value.Trim("'") })
                if ($items -match '(?:^|/)\.{1,2}(?:/|$)' -or ($name -ne 'exclude' -and !$items.Count)) {
                    throw "Invalid path in phase ${Id}: $name"
                }
                $values[$name] = $items
            }
        }
    }
    if ($values.Count -ne 6) { throw "Incomplete scope in phase $Id" }
    $order = [regex]::Match($selected.Value, '(?m)^Order ([1-9][0-9]*) ')
    if (-not $order.Success) { throw "Missing order in phase $Id" }
    [pscustomobject]@{
        Id = $Id
        Order = [int]$order.Groups[1].Value
        GameGroup = $selected.Value -cmatch '(?m)^Order .*parallel [CDE] with '
        Values = $values
    }
}

function Invoke-Gate {
    param(
        [string]$Name,
        [string]$Executable,
        [string[]]$ArgumentList,
        [int]$Tail = 4
    )
    $log = Join-Path $runDir "$Name.log"
    $ErrorActionPreference = 'Continue'
    $PSNativeCommandUseErrorActionPreference = $false
    & $Executable @ArgumentList 2>&1 | Out-File -LiteralPath $log -Encoding utf8 -ErrorAction Stop
    $code = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
    Write-Host "$Name exit=$code  $log"
    if ($Tail) {
        Get-Content -LiteralPath $log -Tail $Tail | ForEach-Object {
            Write-Host $_.Substring(0, [Math]::Min(300, $_.Length))
        }
    }
    return $code
}

$gitRoot = Get-GitOutput rev-parse --show-toplevel
if ([IO.Path]::GetFullPath($gitRoot) -ne [IO.Path]::GetFullPath($repoRoot)) {
    throw 'Run from the assigned checkout root.'
}
$startCommit = Get-GitOutput rev-parse --verify "$Start^{commit}"
$gitPrefix = @('-c', "safe.directory=$($repoRoot.Replace('\', '/'))")
& $git @gitPrefix merge-base --is-ancestor $startCommit HEAD
if ($LASTEXITCODE -ne 0) { throw 'Start commit must be an ancestor of checkout HEAD.' }
$entries = @($Phase | Sort-Object -Unique | ForEach-Object { Get-PhaseScope $_ } | Sort-Object Order)
$filesByMode = @{ review = @(); table = @() }
$suite = @()
$modules = @()
foreach ($entry in $entries) {
    $scopePaths = $entry.Values.paths
    $files = @(Get-GitOutput ls-tree -r --name-only 8bfa45a -- @scopePaths |
        Where-Object { $_.EndsWith('.py') -and $_ -notin $entry.Values.exclude })
    if ($files.Count -ne $entry.Values.expected) {
        throw "Phase $($entry.Id) expected $($entry.Values.expected) files, got $($files.Count)."
    }
    $filesByMode[$entry.Values.mode] += $files
    $suite += $entry.Values.suite
    $modules += $entry.Values.module
    Write-Host "Phase $($entry.Id) $($entry.Values.mode) files=$($files.Count)"
}
if ($entries.Count -gt 1 -and ($entries | Where-Object GameGroup)) {
    $suite += 'tests/unit/core/test_cards.py', 'tests/unit/models/test_tcg_models.py'
}
$reviewFiles = @($filesByMode.review | Sort-Object -Unique)
$tableFiles = @($filesByMode.table | Sort-Object -Unique)
if ($tableFiles | Where-Object { $_ -in $reviewFiles }) {
    throw 'The same file is assigned both table and review modes.'
}
$files = @($reviewFiles + $tableFiles | Sort-Object -Unique)
$suite = @($suite | Select-Object -Unique)
$suite = @($suite | Where-Object {
    $item = $_
    -not ($suite | Where-Object { $item.StartsWith("$_/") })
})
$modules = @($modules | Select-Object -Unique)

$changed = @(
    Get-GitOutput -c core.quotePath=false diff --name-only --no-renames $startCommit --
    Get-GitOutput -c core.quotePath=false diff --cached --name-only --no-renames --
    Get-GitOutput -c core.quotePath=false diff --name-only --no-renames --
    Get-GitOutput -c core.quotePath=false ls-files --others --exclude-standard
)
# Ignore only the exact reconciled, unstaged workflow patch in the primary checkout.
if ($repoRoot -eq $primary) {
    $workflow = '.agents/skills/dev-workflow'
    $patch = & $git -c core.safecrlf=false diff --binary -- $workflow | & $git hash-object --stdin
    if ($patch -eq '8dd415602fe46f2624ec296ad04113d058826ec8') {
        $known = @(Get-GitOutput diff --name-only -- $workflow)
        $changed = @($changed | Where-Object { $_ -cnotin $known })
        $changed += @(Get-GitOutput diff --cached --name-only $startCommit -- $workflow)
    }
}
$outside = @($changed | Where-Object { $_ -cnotin $files } | Sort-Object -Unique)
if ($outside.Count) { throw "Changed files outside scope: $($outside -join ', ')" }
foreach ($file in ($files + $suite)) {
    if (-not (Test-Path -LiteralPath $file)) { throw "Missing scoped path: $file" }
}
Write-Host "Start $startCommit  files=$($files.Count)  suites=$($suite -join ', ')"

$candidateCheck = @"
import ast
from pathlib import Path
import sys

total = 0
for name in sys.argv[1:]:
    if not name.startswith('tests/'):
        continue
    tree = ast.parse(Path(name).read_bytes(), filename=name)
    missing = sorted(node.lineno for node in ast.walk(tree)
                     if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                     and node.name.startswith('test_') and ast.get_docstring(node) is None)
    total += len(missing)
    print(f'{name}: {len(missing)}')
    if '--locations' in sys.argv:
        for lineno in missing:
            print(f'  line {lineno}')
print(f'Missing test docstring candidates: {total} (manual review)')
"@
if ($DryRun) {
    & $python -I -c $candidateCheck @files
    if ($LASTEXITCODE -ne 0) { throw 'Candidate check failed.' }
    return
}

$runDir = Join-Path ([IO.Path]::GetTempPath()) ("scrydex-scope-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $runDir | Out-Null
Write-Host "Full logs $runDir"
$base = Join-Path $runDir 'start'
$archive = "$base.zip"
if ($reviewFiles.Count) {
    if (0 -ne (Invoke-Gate 'archive' $git ($gitPrefix + @(
        'archive', '--format=zip', '-o', $archive, $startCommit, '--'
    ) + $reviewFiles))) { throw 'Could not archive review files.' }
    Expand-Archive -LiteralPath $archive -DestinationPath $base
}

$savedEnv = @{}
foreach ($name in @('PYTHONPATH', 'PYTHONDONTWRITEBYTECODE', 'TEMP', 'TMP', 'SCRYDEX_API_KEY', 'SCRYDEX_TEAM_ID', 'RUFF_CACHE_DIR')) {
    $savedEnv[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
}
try {
    $env:PYTHONPATH = (Resolve-Path -LiteralPath src).ProviderPath
    $env:PYTHONDONTWRITEBYTECODE = '1'
    $env:TEMP = $env:TMP = $runDir
    $env:RUFF_CACHE_DIR = Join-Path $runDir 'ruff-cache'
    $env:SCRYDEX_API_KEY = $env:SCRYDEX_TEAM_ID = $null
    $codes = @(
        Invoke-Gate 'layout' $python (@('.agents/skills/python-layout/scripts/check_style.py', '--strict') + $files) -Tail 10
        Invoke-Gate 'docs' $python (@('-I', '.agents/skills/docstring-writing/scripts/lint_docs.py') + $files) -Tail 1
        Invoke-Gate 'manual-candidates' $python (@('-I', '-c', $candidateCheck, '--locations') + $files) -Tail 1
        if ($tableFiles.Count) {
            $tableCheck = @"
import ast
from pathlib import Path
import subprocess
import sys

commit, root, *files = sys.argv[1:]
different = []
for file in files:
    original = subprocess.check_output(['git', '-c', f'safe.directory={root}', 'show', f'{commit}:{file}'])
    if ast.dump(ast.parse(original)) != ast.dump(ast.parse(Path(file).read_bytes())):
        different.append(file)
for file in different:
    print(f'AST changed: {file}')
raise SystemExit(bool(different))
"@
            Invoke-Gate 'ast-table' $python (@('-I', '-c', $tableCheck, $startCommit, $repoRoot.Replace('\', '/')) + $tableFiles)
        }
        if ($reviewFiles.Count) {
            $assertCheck = @"
import ast, sys
from pathlib import Path

def checks(path):
    return [ast.dump(n) for n in ast.walk(ast.parse(path.read_bytes())) if isinstance(n,ast.Assert)]

base = Path(sys.argv[1])
changed = [f for f in sys.argv[2:] if f.startswith('tests/') and checks(base/f) != checks(Path(f))]
for f in changed:
    print(f'Assertion inventory changed: {f}')
raise SystemExit(bool(changed))
"@
            Invoke-Gate 'assertions' $python (@('-I', '-c', $assertCheck, $base) + $reviewFiles)
            Invoke-Gate 'ast-review' $python (@('-I', '.agents/skills/docstring-writing/scripts/astcheck.py', $base, '.') + $reviewFiles)
        }
        Invoke-Gate 'ruff' $python (@('-m', 'ruff', 'check') + $files)
        foreach ($module in $modules) {
            Invoke-Gate "import-$module" $python @('-c', "import $module")
        }
        $pytestTemp = Join-Path $runDir 'pytest'
        $pytestCache = (Join-Path $runDir 'pytest-cache').Replace('\', '/')
        Invoke-Gate 'pytest' $python (@('-m', 'pytest', '-q', '--basetemp', $pytestTemp, '-o', "cache_dir=$pytestCache") + $suite)
        Invoke-Gate 'diff' $git ($gitPrefix + @('diff', '--check', $startCommit, '--') + $files)
    )
    if ($codes | Where-Object { $_ -ne 0 }) { throw "One or more gates failed. Logs: $runDir" }
}
finally {
    foreach ($name in $savedEnv.Keys) {
        [Environment]::SetEnvironmentVariable($name, $savedEnv[$name], 'Process')
    }
}
