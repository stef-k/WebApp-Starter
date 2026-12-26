# Schedule and verify backups

Reuse the [server identity and paths](deployment.md#shared-setup). Finish
initial setup first. Add one **separate backup task** for this installation.
The executable writes snapshots under the active data directory and exits.
The server task keeps its existing arguments and trigger.

## Choose a backup window

| Enabled SQLite stores | New files expected per successful run |
| --- | --- |
| Business database only | `backups/<database-stem>-<UTC>-<suffix>.sqlite` |
| Named accounts only | `backups/accounts/accounts-<UTC>-<suffix>.sqlite` |
| Both | Business first, then accounts |
| Neither | Skip scheduling. The command exits with code 2. |

Each file is an independent, integrity-checked SQLite snapshot. Individual
stores can be backed up online. If records depend on accounts or you need
one consistent recovery point, stop the server and other writers for the
whole run. In that case run the task manually during a maintenance window
with no timer enabled or daily trigger configured. A quiet hour alone cannot guarantee
consistency.

Save `settings.toml`, any shared-password `auth.json`, other app files and
the matching program package separately. Protect copies as carefully as
the original data, including account hashes and notes. Copy each complete
set off the host to protected storage. Monitor free space for full snapshots,
temporary files and future runs. These examples never prune old backups.

SQLite snapshots omit optional Word templates. Copy the complete private
`documents/` directory while authors are not editing it. Store these trusted
files separately from untrusted uploads, even in installations without SQLite.

## Attachment backups

Lowering `uploads.max_file_size_mb` only affects new uploads. Plan storage
for all committed attachments, including files above the current limit.

Use the usual `--backup` command. Once the business database has upload
metadata, the command pairs each business snapshot with a sibling directory.
For example, keep `app-20261224T120000Z-12345678.sqlite` and
`app-20261224T120000Z-12345678.uploads/` together. This applies even when
`features.uploads` has since been turned off. With `features.database` off,
the command skips both. Stop all writers and separately preserve the business
store with its SQLite sidecars and entire private uploads folder in that case.

The snapshot includes committed files with generic owners or app-managed
links. Drafts and pending deletions are removed from the copy. A user with
an unfinished form must upload the files again after restoration. The command
checks byte counts and SHA-256 digests against the snapshot and writes
`COMPLETE` inside the attachment directory last. This marker covers the
business backup only. A later account backup failure still fails the command.

Require a successful exit and the matching complete pair. A missing file,
concurrent deletion, changed contents or insufficient space can leave a
partial directory. Keep the last good set. Check the source files, permissions
and free space, then retry with all writers stopped. Never combine attempts
or supply a missing marker by hand.

For a [local attachment example](uploads.md), the server needs read and
write access to the private folder. Keep trusted Word templates separate.

## Linux systemd

Review [webapp-backup.service](deployment/webapp-backup.service) and
[webapp-backup.timer](deployment/webapp-backup.timer). Adapt the same paths
and identity in each deployment. From the source directory, with unused
unit names, run the following.

```sh
# Install the one-shot action and its matching timer.
sudo install -m 0644 docs/deployment/webapp-backup.service docs/deployment/webapp-backup.timer /etc/systemd/system/
sudo systemctl daemon-reload
# Trigger a test independently of the caller's working directory.
(cd / && sudo systemctl start webapp-backup.service)
# Look for a fresh run, Result=success, ExecMainStatus=0 and the verified paths.
systemctl show webapp-backup.service -p ExecMainStartTimestamp -p Result -p ExecMainStatus
sudo journalctl -u webapp-backup.service -n 20 --no-pager
```

A successful one-shot service becomes inactive. For daily online backups,
enable the [timer](https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html)
after checking the files. It runs at 02:15 local time, catches up once
after a missed run and leaves an already running service alone.

```sh
# Enable the schedule and check the next run.
sudo systemctl enable --now webapp-backup.timer
systemctl list-timers webapp-backup.timer
```

To stop future triggers, run `sudo systemctl disable --now webapp-backup.timer`.
Let any active backup finish. To diagnose a failure when no backup is running,
use the same action directly.

```sh
# Check the printed paths and exit status under the server identity.
sudo -u webapp /opt/webapp/webapp --backup --data-dir /var/lib/webapp --non-interactive
echo "$?"
```

## Windows Task Scheduler

Use **Create Task** in the root library. Keep the existing server task.
Follow the [startup guide](deployment.md#windows-task-scheduler) for batch
logon rights and quoted paths.

| Field | Value |
| --- | --- |
| Name | `WebAppBackup` |
| General | Local WebAppSvc, run whether logged on or not, standard privileges |
| Trigger | Daily at 02:15 local time for online backups. Omit for manual coordinated runs. |
| Program | `C:\Office\WebApp\webapp.exe` |
| Add arguments | `--backup --data-dir "C:\OfficeData\WebApp" --non-interactive` |
| Start in | `C:\Office\WebApp` without quotes |
| Conditions | Remove idle, power or network requirements that could skip or interrupt a run. |
| Settings | Allow on demand. If already running, do not start a new instance. |

Save with the Windows account password. In elevated PowerShell, check the
[run result](https://learn.microsoft.com/en-us/powershell/module/scheduledtasks/get-scheduledtaskinfo)
before and after triggering the task.

```powershell
# Record the previous run and existing files. Skip the listing on a first run.
Get-ScheduledTaskInfo -TaskPath '\' -TaskName WebAppBackup
Get-ChildItem 'C:\OfficeData\WebApp\backups' -Recurse -Filter *.sqlite |
    Select-Object FullName, LastWriteTimeUtc
# Launch from a different directory.
Set-Location C:\
Start-ScheduledTask -TaskPath '\' -TaskName WebAppBackup
# Repeat these checks until LastRunTime advances and the task returns to Ready.
Get-ScheduledTask -TaskPath '\' -TaskName WebAppBackup | Select-Object State
Get-ScheduledTaskInfo -TaskPath '\' -TaskName WebAppBackup
# Expect LastTaskResult 0 and a new file for every enabled store.
Get-ChildItem 'C:\OfficeData\WebApp\backups' -Recurse -Filter *.sqlite |
    Select-Object FullName, LastWriteTimeUtc
```

Disable future starts with `Disable-ScheduledTask -TaskPath '\' -TaskName WebAppBackup`.
Task Scheduler does not capture standard output by default. If needed, wait
for the task to finish and reproduce the action as WebAppSvc in PowerShell.

```powershell
# This creates a separate set of snapshots and prints its own paths.
& 'C:\Office\WebApp\webapp.exe' --backup --data-dir "C:\OfficeData\WebApp" --non-interactive
$LASTEXITCODE
```

## Confirm or reject a run

Check for **exit 0 and every new expected file**. Match the console or
journal's `Verified business backup` and `Verified account backup` paths
to the files. On Windows compare the directory contents with the prior
listing and check timestamps against the scheduled run. Record the paths
together. The two filenames may have different timestamps and suffixes.

Treat a missed run, nonzero result or missing file as a failed set.
The business file can remain if the account backup fails. Keep the last
complete set, resolve the error and repeat the whole command. Overlap
protection applies only to starts of the same scheduler entry. Avoid direct
commands and duplicate tasks during a scheduled run.

For a failure drill, use a **disposable installation** with both stores
initialized, the server stopped and no previous backups. Create a
`backups` directory and an empty regular file named `accounts` inside it.
Trigger the backup task. Expect exit 2, one new business file and no account
snapshot. Move the test file aside and trigger again to check recovery.
Never replace a live backup directory.

## Prove recovery in isolation

For a business database restore, enable
[`database.confirm_creation`](configuration.md#require-approval-for-a-new-database)
in the test settings and run unattended as shown below. An existing
restored database may lack `.database-initialized`. Normal database
checks still apply. If the file disappears, stop and restore it again.
Never approve a new empty database during recovery. Do not copy
`.starter-setup.lock` from another installation.

1. On a private test host, use the matching executable and a **new empty**
   data directory. Apply the [same private permissions](deployment.md#install-and-initialize)
   as the original. Copy the saved settings and applicable `auth.json` there.
   Restore any saved `documents/` under the test data directory. Restrict changes
   to trusted authors and verify a sample export before going live.
2. Copy the selected business snapshot under the configured `database.filename`
   (inventory uses `inventory.sqlite`). Copy the named account snapshot as
   `.starter-accounts.sqlite`. Skip disabled stores. Confirm every required
   file is present before startup to avoid initializing an empty database.
   For an attachment backup, first check the matching `COMPLETE` marker.
   Copy all files except that marker into a new empty `uploads/` folder
   inside the test data directory. Never merge with newer files. Before
   starting, run `webapp --data-dir <absolute-test-directory> --backup` on
   the copy with the business database enabled. This verifies every required
   file against restored metadata. Stop on failure. After startup, open a
   known attachment with an authorized account if uploads are enabled.
3. In the **test copy only**, set `server.host` to `"127.0.0.1"`,
   `server.port` to an unused port such as `5013` and `server.open_browser`
   to `false`. For loopback HTTP testing of a copy normally served via HTTPS,
   set `authentication.secure_cookie = false` in the copy only. Use a fresh
   browser profile. Isolate any app integrations from live systems.
4. Start the copy in the foreground. Use the actual test directory and the
   corresponding service identity. Do not schedule this instance.

```sh
# Linux restore drill
sudo -u webapp /opt/webapp/webapp --data-dir /var/lib/webapp-restore --non-interactive
```

```powershell
# Windows restore drill
& 'C:\Office\WebApp\webapp.exe' --data-dir 'C:\OfficeData\WebApp-Restore' --non-interactive
```

Visit `http://127.0.0.1:5013/`. Verify a known record predating the backup
and, where enabled, sign in with a restored account and confirm its role
and access. Check for older assignments that should no longer apply.
Stop with Ctrl+C. Keep the test data private. For a live restore, first stop
writers and scheduled jobs and preserve the original files and sidecars.
[Restoring an older snapshot loses subsequent changes](running.md#upgrade-without-moving-data).
