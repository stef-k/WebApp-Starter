# Unattended office startup

Use one scheduler entry per application. The native packages install nothing.
These examples keep the server on loopback. For LAN use, follow the
[private HTTPS guide](https.md) before allowing clients to connect.

**Upgrade note** — `--non-interactive` now suppresses browser launch as well
as prompts, even with `server.open_browser = true`. Leave this flag on
scheduled tasks and services. A desktop shortcut that needs a browser should
use `--open-browser` instead. To skip the browser while allowing prompts, use
`--no-browser`. See [launch examples](running.md#choose-whether-to-open-a-browser).

## Shared setup

| Setting | Linux | Windows |
| --- | --- | --- |
| Service or task | `webapp.service` | `\WebApp` |
| Dedicated local identity | `webapp` user and group | `COMPUTERNAME\WebAppSvc` |
| Program and working directory | `/opt/webapp` | `C:\Office\WebApp` |
| Executable in that directory | `webapp` | `webapp.exe` |
| Persistent local directory | `/var/lib/webapp` | `C:\OfficeData\WebApp` |

For an existing deployment, inspect the current service or task settings,
identity, executable and data path first. Reuse that entry and data directory.
Avoid registering a duplicate or initializing credentials again.

### Inspect an existing deployment

These read-only commands show the configured launch details. Substitute
the current service or task name if it differs.

```sh
# Inspect the effective identity, paths and command, including unit overrides.
systemctl show webapp.service -p LoadState -p User -p Group -p WorkingDirectory -p ExecStart
```

```powershell
# In elevated PowerShell, inspect the root task without running or changing it.
$task = Get-ScheduledTask -TaskPath '\' -TaskName WebApp -ErrorAction Stop
$task.Principal | Select-Object UserId, LogonType, RunLevel
$task.Actions | Select-Object Execute, Arguments, WorkingDirectory
# Compare the boot trigger and recovery policy with the settings below.
$task.Triggers
$task.Settings | Select-Object MultipleInstances, RestartCount, RestartInterval, ExecutionTimeLimit
```

### Create the service identity and directories

Run only the commands for your platform, once on a **fresh** installation.
Check the names and paths are unused first. For Ubuntu or Debian use a shell.

```sh
# Create the webapp system account and matching group without a login shell.
sudo useradd --system --user-group --no-create-home --shell /usr/sbin/nologin webapp
# Administrators install the program. Only the service account needs to write data.
sudo install -d -m 0755 -o root -g root /opt/webapp
sudo install -d -m 0700 -o webapp -g webapp /var/lib/webapp
```

On Windows, open elevated 64-bit Windows PowerShell.

```powershell
# Choose a password for the Windows account, separate from the web login.
New-LocalUser -Name WebAppSvc -Password (Read-Host 'Service account password' -AsSecureString)
# Create the two local directories. Set their permissions before adding data.
New-Item -ItemType Directory -Path 'C:\Office\WebApp', 'C:\OfficeData\WebApp'
```

### Install and initialize

1. Extract the complete archive into the program directory as an
   administrator. Give the service identity read and execute access to the
   program tree. Only administrators should be able to replace program files.
2. On Windows, use the data directory's Security tab to grant **Modify** to
   WebAppSvc and retain access for Administrators and SYSTEM. Remove inherited
   access for other users. Keep settings, databases and backups private.
3. For a fresh install, copy the package's `settings.example.toml` to
   `settings.toml` in the data directory. Preserve any existing settings.
   On Linux ensure the copy belongs to `webapp:webapp` with mode `0600`.
   Set `host = "127.0.0.1"`, `port = 5003` and `open_browser = false` under
   `[server]`. Select the [authentication mode](running.md#optional-authentication).
   Keep the package's required features enabled.
4. Before enabling automatic start, initialize new credentials locally.
   Run the appropriate command below in an interactive terminal. Skip this
   step for public sites and already initialized accounts. Never put a
   password in scheduler arguments.

On Linux, use the service identity from an administrator shell.

```sh
# Initialize the web password as the service user before enabling systemd.
sudo -u webapp /opt/webapp/webapp --data-dir /var/lib/webapp --set-password
```

On Windows, run PowerShell as WebAppSvc for interactive setup if permitted,
or as an administrator with access to the private directory.

```powershell
# Set the initial web password interactively before scheduling the executable.
& 'C:\Office\WebApp\webapp.exe' --data-dir 'C:\OfficeData\WebApp' --set-password
```

When [database creation needs approval](running.md#confirm-database-creation),
run the executable locally with the same `--data-dir` and without
`--set-password` or `--non-interactive`. Check the path, approve only a new
installation and verify the site. Stop this foreground run before enabling
systemd or Task Scheduler. Unattended startup exits with status 2 if
approval is still required, even after successful credential provisioning.

Use the same paths and service identity for startup, backups and diagnostics.
For another application choose distinct names, paths and port. Never point
two instances at the same live data.

## Linux systemd

From the source tree, inspect [webapp.service](deployment/webapp.service)
and adapt a copy if needed. For spaces use
`WorkingDirectory=/opt/Office App` and
`ExecStart="/opt/Office App/webapp" --data-dir "/var/lib/Office App" --non-interactive`.
Install the system unit on a host without a conflicting service.

```sh
# Install the reviewed unit and refresh the system manager's unit definitions.
sudo install -m 0644 docs/deployment/webapp.service /etc/systemd/system/webapp.service
sudo systemctl daemon-reload
# Start now and at boot, then check the service and its current-boot messages.
sudo systemctl enable --now webapp.service
sudo systemctl status webapp.service
sudo journalctl -u webapp.service -b -n 40 --no-pager
```

The system manager starts the service at boot without a desktop session.
[Restart on failure](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html#Restart=)
waits 15 seconds. The [start limit](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html#StartLimitIntervalSec=)
allows three starts in five minutes, including manual starts. If the limit
is reached, fix the error, run `sudo systemctl reset-failed webapp.service`
and then `sudo systemctl start webapp.service`.

For the duplicate-start check, compare the two nonzero PIDs below.

```sh
# Starting an active service again should leave its original process running.
systemctl show -p MainPID --value webapp.service
sudo systemctl start webapp.service
systemctl show -p MainPID --value webapp.service
```

## Windows Task Scheduler

In Task Scheduler Library select **Create Task** as an administrator.
Use these settings for the root task named **WebApp**.

| Tab | Settings |
| --- | --- |
| General | Select the computer's local WebAppSvc account. Run whether user is logged on or not. Leave highest privileges off. Supply the account password when saving. |
| Triggers | At startup, enabled. |
| Actions | Start a program. Browse to `C:\Office\WebApp\webapp.exe`. |
| Add arguments | `--data-dir "C:\OfficeData\WebApp" --non-interactive` |
| Start in | `C:\Office\WebApp` without quotes. |
| Conditions | Remove idle, AC power and network requirements that could prevent startup or stop the server. |
| Settings | Allow on-demand start. Restart after failure every minute, twice. Clear the execution time limit. If already running, do not start a new instance. |

For a path containing spaces, browse to the executable, keep **Start in**
unquoted and quote the data path in **Add arguments**. The account needs
[Log on as a batch job](https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-10/security/threat-protection/security-policy-settings/log-on-as-a-batch-job).
Update the stored credentials when the account password changes.

Use elevated PowerShell. Once the first start responds, repeat the start
and confirm that only the original process remains.

```powershell
# Start once, verify the HTTP response below, then repeat this block.
Start-ScheduledTask -TaskName WebApp
# Check for Running and inspect the most recent start time and result.
Get-ScheduledTask -TaskName WebApp
Get-ScheduledTaskInfo -TaskName WebApp
# Expect one matching path with the same process ID on both runs.
Get-CimInstance Win32_Process -Filter "Name='webapp.exe'" |
    Where-Object ExecutablePath -eq 'C:\Office\WebApp\webapp.exe' |
    Select-Object ProcessId, ExecutablePath
```

See Microsoft’s [restart settings](https://learn.microsoft.com/en-us/windows/win32/taskschd/taskschedulerschema-restartonfailure-settingstype-element)
and [execution time limit](https://learn.microsoft.com/en-us/windows/win32/taskschd/tasksettings-executiontimelimit).
The [instance policy](https://learn.microsoft.com/en-us/powershell/module/scheduledtasks/new-scheduledtasksettingsset)
applies to the same task. Neither scheduler prevents someone from manually
launching a second copy. Task Scheduler shows running state and the last
result. Check task History if enabled for launch failures such as a bad
program path.

If **Last Run Time** stays blank after a start attempt or the scheduler
reports `2147943785` (`0x80070569`), ask the policy administrator to check
the account's effective batch logon rights, including any denial. That
[logon error](https://learn.microsoft.com/en-us/windows/win32/debug/system-error-codes--1300-1699-)
occurs before the executable starts. Application exit code 2 means the
executable ran and reported a problem such as missing credentials or
invalid settings. For a completed action with an error, inspect the exit code
and reproduce the launch in a terminal after disabling and stopping the task.
Use the same identity where permitted. Stop the diagnostic process with
Ctrl+C before re-enabling the task.

```powershell
# With the task stopped, reproduce its working directory and exact arguments.
Set-Location 'C:\Office\WebApp'
& 'C:\Office\WebApp\webapp.exe' --data-dir 'C:\OfficeData\WebApp' --non-interactive
# Read the process exit code immediately after it exits.
$LASTEXITCODE
```

## Verify the installation

Run on the host. Use `curl.exe` in Windows PowerShell. This GET discards the
body and deliberately does not follow redirects.

```sh
# Print the first response headers and discard the body.
curl --max-time 5 -sS -D - -o /dev/null http://127.0.0.1:5003/
```

```powershell
# Call curl.exe explicitly and discard the body using the Windows null device.
curl.exe --max-time 5 -sS -D - -o NUL http://127.0.0.1:5003/
```

Expect 200 for a public home or 302 with `Location: /login` for the
login-required home. This checks HTTP responsiveness only. Sign in, open a
known inventory record and note its tag. During an agreed reboot window,
restart the host. Verify automatic startup from the current boot's logs or
task start time, check the response again and confirm the same record.
Repeat after a deliberate service stop and start. Compare the PID before and
after a duplicate start while running.

For failure testing, use a disposable installation with authentication enabled
and a fresh data directory containing only `settings.toml`. Skip credential
setup. Expect an application exit code of 2 and bounded retries. The Linux
journal or a foreground launch with the same arguments should report missing
local setup. Stop automatic starts before initializing credentials. Never
delete a live credential file to simulate failure.

## Application and startup diagnostics

Run only one server per data directory. Restrict its `logs` subfolder to
the service identity and administrators. Check [runtime diagnostics](diagnostics.md)
for reference lookup, permissions and disk limits. When enabled with level INFO,
a successful launch writes a ready event to `logs/application.log`. If the file
is missing, check the service's standard error for a fallback event.

Use [bounded startup transcripts](diagnostics.md#keep-two-bounded-startup-transcripts) to keep the current and
previous launch output using the same service or task.

## Scheduled backups

Use the [scheduled backup and restore guide](backups.md) to add a separate
daily task. Keep the server task unchanged.

## Stop, upgrade or remove

Pause users and other writers first. On Linux run
`sudo systemctl disable --now webapp.service`. On Windows run
`Disable-ScheduledTask -TaskName WebApp` and then
`Stop-ScheduledTask -TaskName WebApp` in elevated PowerShell. Confirm the
process is gone before replacing files.

For an upgrade, follow the [backup and cutover steps](running.md#upgrade-without-moving-data).
Update both program and working paths if they changed. Keep the existing
data directory. On Linux reload units and enable as above. On Windows run
`Enable-ScheduledTask -TaskName WebApp` then `Start-ScheduledTask -TaskName WebApp`.
Repeat the verification.

For permanent removal after disabling and stopping, remove just the installed
`/etc/systemd/system/webapp.service` and run `sudo systemctl daemon-reload`,
or use `Unregister-ScheduledTask -TaskName WebApp` and confirm on Windows.
Retain the protected data directory and backups.
