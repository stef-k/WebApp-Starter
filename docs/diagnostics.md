# Keep two bounded startup transcripts

For intermittent startup problems, temporarily replace the **server action**
in the [unattended startup guide](deployment.md). Leave the backup task alone.
These optional scripts use the existing executable, service identity, working
directory and settings. No changes to application code or host logging policy
are required.

Each launch moves `current.log` to `previous.log`, replacing the older run.
This includes automatic retries. Each file holds the first 65,536 bytes of
combined standard output and standard error, up to 128 KiB total. The scripts
continue draining output after the limit. A line or character can be cut off.
Windows PowerShell converts lines to UTF-8, so encoding and ordering can differ
from a terminal. The scheduler records the process result separately.

Use a **new private directory per instance**. Application output can contain
private data. Restrict access to the service identity and administrators.
Review and redact before sharing. Capture starts before the app and depends
on writable storage. A missing script or log directory can prevent startup.

First record the original action and [stop the server](deployment.md#stop-upgrade-or-remove).
Confirm the process is gone. Keep a single scheduler entry with the original
duplicate-start protection. Use absolute paths throughout.

## Linux systemd

Review [capture.sh](deployment/capture.sh). On Debian or Ubuntu, from the
source tree, with unused destination paths, run the following.

```sh
# Keep the script administrator-owned and its output private.
sudo install -D -m 0755 docs/deployment/capture.sh /usr/local/lib/webapp/capture.sh
sudo install -d -m 0700 -o webapp -g webapp /var/log/webapp
# Add a dedicated override for this unit only.
sudo install -d /etc/systemd/system/webapp.service.d
sudo tee /etc/systemd/system/webapp.service.d/capture.conf >/dev/null <<'UNIT'
[Service]
# Clear the original action before setting its replacement.
ExecStart=
ExecStart=/bin/bash /usr/local/lib/webapp/capture.sh /opt/webapp/webapp /var/lib/webapp /var/log/webapp
UNIT
sudo systemctl daemon-reload
sudo systemctl enable --now webapp.service
```

Keep systemd's default [control-group stop behavior](https://www.freedesktop.org/software/systemd/man/latest/systemd.kill.html#KillMode=)
so the server and pipe reader stop with Bash. The service's main PID now
identifies Bash. Use the same `systemctl stop` procedure.

```sh
# Check the latest invocation and earlier attempts, then read the output.
systemctl show webapp.service -p ActiveState -p Result -p ExecMainStatus
sudo journalctl -u webapp.service -b -n 40 --no-pager
sudo ls -l /var/log/webapp
sudo cat /var/log/webapp/current.log
```

## Windows Task Scheduler

Review [capture.ps1](deployment/capture.ps1). Copy it to
`C:\Office\Diagnostics\capture.ps1`. Only administrators should be able
to modify it. Give WebAppSvc read and execute access. Create the separate
`C:\OfficeData\WebAppLogs` folder. In its Security tab remove inherited
access for other users. Grant WebAppSvc **Modify**, retaining Administrators
and SYSTEM access. Check that the script complies with local signing and
execution policies. Do not lower those policies.

Edit the existing **WebApp** task's single action. Use Windows PowerShell
5.1 with [the script and its arguments after -File](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_powershell_exe?view=powershell-5.1).

| Field | Value |
| --- | --- |
| Program | `C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe` |
| Add arguments | `-NoProfile -NonInteractive -File "C:\Office\Diagnostics\capture.ps1" "C:\Office\WebApp\webapp.exe" "C:\OfficeData\WebApp" "C:\OfficeData\WebAppLogs"` |
| Start in | `C:\Office\WebApp` |

Save the task. Use elevated PowerShell.

```powershell
# Start the same task and check its state and last result.
Enable-ScheduledTask -TaskPath '\' -TaskName WebApp
Start-ScheduledTask -TaskPath '\' -TaskName WebApp
Get-ScheduledTask -TaskPath '\' -TaskName WebApp | Select-Object State
Get-ScheduledTaskInfo -TaskPath '\' -TaskName WebApp
# Inspect file sizes and the merged stdout and stderr transcript.
Get-ChildItem 'C:\OfficeData\WebAppLogs'
Get-Content 'C:\OfficeData\WebAppLogs\current.log' -Encoding UTF8
```

## Verify capture and retention

Use a disposable installation and a fresh log directory. Disable automatic
retries during the drill to inspect one start at a time. On Linux temporarily
add `Restart=no` to the drop-in and reload systemd. On Windows clear the
restart-on-failure option.

1. With authentication enabled and credentials missing in a fresh test data
   directory, start the task. Expect a new `current.log` with `Startup failed`
   on stderr and a completed action with exit code 2. A running task has no
   final exit code yet.
2. Stop the task, initialize the test account using the startup guide and
   start again. Expect `Serving at` and `Settings` on stdout. Check the HTTP
   response and sign in. The failure should now be in `previous.log`.
3. Stop the task, confirm the executable exited and start again. Expect
   only two transcripts, both from successful starts. Restore the original
   retry settings after the drill.

If no fresh transcript appears, first check task History or the systemd
journal for scheduling errors such as a denied batch logon. Then check
the script path, permissions, free space and execution policy. The script
itself can fail before the application starts. Compare timestamps with the
latest run. An old file cannot establish that the current launch succeeded.

## Remove capture

Stop and disable the task and confirm the server exited. On Linux remove
only the `capture.conf` drop-in created above and run `sudo systemctl daemon-reload`.
On Windows restore the original executable, arguments and working directory.
Re-enable and start the original entry and check HTTP responsiveness.
Remove the installed capture script and the two private transcripts when
no longer needed, following local retention rules. Keep application data intact.
