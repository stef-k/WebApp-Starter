# Find an error by reference

With [application diagnostics enabled](configuration.md#application-diagnostics),
ask the user for the 32-character reference shown on an unexpected error page.
Search `logs/application.log` and numbered copies **inside the data directory**
printed at startup. Run one of these commands from that directory, replacing
the example reference.

```powershell
Select-String -Path .\logs\application.log* -SimpleMatch '0123456789abcdef0123456789abcdef'
```

```sh
grep -F '0123456789abcdef0123456789abcdef' logs/application.log*
```

Each UTF-8 line is a JSON object with a UTC timestamp, severity, operation,
phase, result and write outcome. An exception can include its class, SQLite
error name and code location. Use these clues with the application's recovery
instructions. A reference confirms delivery to a file or standard error. Older
records can expire. Never assume a write failed or repeat it based on a missing
record. Business transactions need their own [audit history](audit-history.md).

## Storage and recovery

- One Waitress process can serve multiple threads. Never share these files
  between writer processes. Keep the data directory private. Grant only the
  service account and administrators access on Windows, with Modify for the
  service account. On Linux use an owner-only directory (0700) and files
  (0600) owned by that account. Keep logs out of public folders, release
  packages and database snapshots.
- At defaults the current file, `.1` (newest previous) and `.2` use up to
  3 MiB. Budget `(1 + backup_count) × max_size_mb` MiB for new records.
  After reducing retention, stop the server, inspect any surplus files
  such as `application.log.3`, and archive privately or remove just those
  files. Previously larger files can remain until rotated out.
- If opening, formatting, writing or rotating fails, look for
  `"fallback":true` on standard error or in service output. Check free
  space, permissions and file locks. Use ordinary directories and files.
  Links, junctions and multiply linked files are refused. A failed write
  can leave an incomplete line. The next event tries the file again.
  If both destinations fail, no reference is shown.
- Runtime logging starts after installation, database and account setup.
  Checks, builds and maintenance commands do not start it. Setup failures
  go to the console. Use the optional transcripts below for early problems.
  Their size limit can cut off later messages, including fallback events.

See the [application helper](helpers.md#report-a-failure) for handled failures.
Only explicitly selected events are recorded. The file does not collect
console output, third-party logging or a history of page visits.

## Trace a rejected export

Use the [inventory walkthrough](examples.md#one-administrator-and-read-only-visitors)
with test records. This exercise shows how a handled error reaches the
operator without logging the submitted data.

1. Stop inventory. In its data folder, enable [application diagnostics](configuration.md#application-diagnostics)
   in `settings.toml`. Keep the default `INFO` level so warnings are recorded.
2. Restart with the same data folder. Sign in as administrator and add
   an item with tag `=1+1` and name `Test meter`.
3. Filter by `Test meter` and choose **Export CSV**. The app declines the
   download and suggests XLSX. Copy the reference on the error page.
4. Run the [lookup command](#find-an-error-by-reference) for your platform.
   Look for level `WARNING`, operation `export`, phase `csv` and result
   `rejected`. The record omits the tag and item name.
5. Return to the list and choose **Export XLSX**. The spreadsheet keeps
   the original tag as text. The stored item stays unchanged.

If the guidance appears without a reference, check the active settings,
minimum severity and log destination. If a custom layout fails while showing
an error, the [standalone page](presentation.md#recover-when-the-error-page-breaks)
can still show a reference for the rendering failure.

## Keep two bounded startup transcripts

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
