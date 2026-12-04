# Node fixture p8test_sync_user: the local account p8testsync with its home, for sync's other run, which passes it as
# localuser: the cron entry needs the account to exist, and the mirror run needs a home for the account's SSH key.
# Applied before the class.
# Lifted by: nothing to lift: a test account for localuser, not a stand-in
user { 'p8testsync':
  ensure     => present,
  managehome => true,
  shell      => '/bin/bash',
}
