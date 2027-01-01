# @summary Installs what infra_populi::backup_rsnapshot backups need.
#
# Installs the rsnapshot package, creates /etc/rsnapshot.d for the backups' configurations, and installs the helper
# rdiff.sh into the directory of the Hiera key filesystem::bindir.
#
# Module dependencies: none.
class infra_populi::backup_rsnapshot_pre {

  $bindir  = lookup('filesystem::bindir')

  package { [ 'rsnapshot' ]: ensure => present, }

  file { '/etc/rsnapshot.d':
    ensure => directory,
    mode   => '0644',
    owner  => 'root',
    group  => 'root',
  }

  file { "${bindir}/rdiff.sh":
    mode   => '0755',
    owner  => 'root',
    group  => 'root',
    source => 'puppet:///modules/infra_populi/backups/rdiff.sh',
  }

}
