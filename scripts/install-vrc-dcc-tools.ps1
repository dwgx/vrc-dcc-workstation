#Requires -Version 5.1
<#
.SYNOPSIS
  Offline, explicit-target DCC installation. Default: read-only dry-run.
  -Apply changes only the declared dependency and matching project POLICY.
  The Python transaction records preimages and refuses conflicting installation.
  This wrapper never launches Unity or rewrites Cursor/global configuration.
#>
[CmdletBinding()]
param(
    [string]$ProjectPath = (Get-Location).Path,
    [string]$StationPath = (Split-Path -Parent $PSScriptRoot),
    [string]$Avatar,
    [string]$Scene,
    [string]$RootName,
    [switch]$Apply,
    [string]$RollbackReceipt,
    [string]$ReceiptRoot,
    [switch]$RecoverLock,
    [string]$Python = 'python'
)
$ErrorActionPreference = 'Stop'
$script = Join-Path $PSScriptRoot 'install_dcc_tools.py'
$arguments = @('-X', 'utf8', '-B', $script, '--project', $ProjectPath, '--station', $StationPath)
if ($Avatar) { $arguments += @('--avatar', $Avatar) }
if ($Scene) { $arguments += @('--scene', $Scene) }
if ($RootName) { $arguments += @('--root-name', $RootName) }
if ($ReceiptRoot) { $arguments += @('--receipt-root', $ReceiptRoot) }
if ($Apply) { $arguments += '--apply' }
if ($RollbackReceipt) { $arguments += @('--rollback', $RollbackReceipt) }
if ($RecoverLock) { $arguments += '--recover-lock' }
& $Python @arguments
exit $LASTEXITCODE
