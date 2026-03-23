param(
  [string]$TaskName = "PebbleServer",
  [string]$Host = "127.0.0.1",
  [int]$Port = 8000
)

# Registers a per-user scheduled task to run Pebble server at logon.
# Requires: Pebble installed (either `pip install -e .` or installed into a fixed dir).
#
# Vault password must be set in your user environment before logon:
#   setx PEBBLE_VAULT_PASSWORD "your-strong-pass"

$action = New-ScheduledTaskAction -Execute "py" -Argument "-m src.main --server --no-cli --host $Host --port $Port"
$trigger = New-ScheduledTaskTrigger -AtLogOn
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
Write-Output "Registered scheduled task: $TaskName"

