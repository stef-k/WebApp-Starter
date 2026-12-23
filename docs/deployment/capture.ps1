# Optional Windows Task Scheduler action. Supply three absolute paths.
param(
    [Parameter(Mandatory)][string]$Executable,
    [Parameter(Mandatory)][string]$DataDirectory,
    [Parameter(Mandatory)][string]$LogDirectory
)
$ErrorActionPreference = 'Stop'
foreach ($path in @($Executable, $DataDirectory, $LogDirectory)) {
    if ($path -notmatch '^[A-Za-z]:\\') { throw 'Use absolute local paths.' }
}

# Rotate before starting the only writer. The private directory supplies the ACL.
$current = Join-Path $LogDirectory 'current.log'
$previous = Join-Path $LogDirectory 'previous.log'
if (Test-Path -LiteralPath $current -PathType Leaf) {
    Move-Item -LiteralPath $current -Destination $previous -Force
}
$log = [IO.File]::Open($current, 'CreateNew', 'Write', 'Read')
try {
    $remaining = 65536
    # Windows PowerShell may represent native stderr lines as error records.
    # Treat those as transcript text and let the program report its own result.
    $ErrorActionPreference = 'Continue'
    & $Executable --data-dir $DataDirectory --non-interactive 2>&1 | ForEach-Object {
        # Continue reading after 64 KiB, even though no more text is saved.
        if ($remaining -gt 0) {
            $bytes = [Text.Encoding]::UTF8.GetBytes("$_`r`n")
            $count = [Math]::Min($remaining, $bytes.Length)
            $log.Write($bytes, 0, $count)
            $log.Flush()
            $remaining -= $count
        }
    }
    $result = $LASTEXITCODE
} finally {
    $log.Dispose()
}
if ($null -eq $result) { exit 1 }
exit $result
