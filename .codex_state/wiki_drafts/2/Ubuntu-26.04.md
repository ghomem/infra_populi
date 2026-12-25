# Ubuntu 26.04

infra_populi supports Ubuntu 26.04 as it does 24.04. These are the differences you have to act on.

- **apt's lock after a boot:** in the first minutes after a boot on mains power (and, on a laptop whose power adapter is
  named `AC`, at every plug-in of the charger) apt's own jobs hold its lock, so an agent run that installs a package
  fails with `E: Unable to acquire the dpkg frontend lock`. Run the agent again once this shows nothing:

  ```bash
  sudo fuser -v /var/lib/dpkg/lock-frontend
  ```

  To turn this trigger off on a machine:

  ```bash
  sudo touch /etc/udev/rules.d/61-apt.rules
  ```

- **No login records:** there is no utmp, and `who` shows user IDs instead of names. Your own scripts that read `who`,
  `w`, `last`, utmp or wtmp to tell who is logged in must ask logind instead; this prints `active` or `online` while the
  user has a session:

  ```bash
  loginctl show-user USER -p State --value
  ```

- **MySQL (`mysql_server`):** leave `version` out of the declaration; the class then installs `mysql-server`, MySQL 8.4.
  A node moved from 24.04 upgrades its MySQL 8.0 data to 8.4 in place: back up the data first.
- **MariaDB (`mariadb_server`):** the class keeps the data in `/var/lib/mysql`, where the 26.04 package's default is
  `/var/lib/mariadb`: point backups, monitoring and your own scripts at `/var/lib/mysql`.
- **Your own `exec` guards:** do not take a permission answer (`-r`, `-w`, `-x`) from `/usr/bin/test` in an exec's
  command, `unless` or `onlyif`: on 26.04 it ignores the user's other groups and, as root, follows the mode bits. Run the
  file itself, or test inside `sh -c`.
