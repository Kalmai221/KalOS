# One-off update steps

Replacing files and upgrading packages is not always enough. A script here, named after a version,
runs once on every installed system that updates from an older version to that one or later:

| File | Runs |
|---|---|
| `0.4.0.before.sh` | before the packages are upgraded (everything is already downloaded) |
| `0.4.0.sh` | after the new packages and KalOS files are in place |

Both run as root. Fresh installs run neither.

- **before**: for what would make the upgrade fail, such as removing a conflicting package or file,
  or a step Arch announces as needed first. The system still has its old packages and old KalOS files.
  If it fails, nothing is upgraded.
- **after**: for what the new files need: enabling a service, changing a setting existing users
  already have, removing a file left over from the ISO.

Rules:

- Bash, with `set -euo pipefail` already on. `$KALOS_FROM` and `$KALOS_TO` are the versions.
- Safe to run twice: if anything fails, the whole update is offered again and the steps rerun.
- Keep old scripts. A system several versions behind runs all its "before" steps (oldest first),
  upgrades once, then all its "after" steps.
- So a script can meet a newer KalOS than the one it was written for: check that a file, package or
  service exists before touching it.

Example (`0.4.0.sh`):

```bash
if [[ -e /usr/lib/systemd/system/example.service ]]; then
  systemctl enable example.service
fi
```
