# @summary Makes the node run the Puppet agent once at every boot.
#
# Installs a boot script in filesystem::bindir and a oneshot systemd unit, puppet_boot_run, enabled at boot to run it.
# Needs the Hiera key filesystem::bindir.
#
# Module dependencies: none.
class infra_populi::puppet_boot_run(){

    $localbindir = lookup('filesystem::bindir')
    $boot_run_script = "${localbindir}/puppet_boot_run.sh"

    file { $boot_run_script:
        ensure => present,
        owner  => 'root',
        group  => 'root',
        mode   => '0750',
        source => ('puppet:///modules/infra_populi/etc/puppet_boot_run.sh')
    }

    file { '/etc/systemd/system/puppet_boot_run.service':
        mode    => '0644',
        owner   => 'root',
        group   => 'root',
        content => template('infra_populi/etc/puppet_boot_run.service.erb'),
        notify  => Exec[ 'Reload systemd' ]
    }

    exec { 'Reload systemd' :
        name        => '/bin/systemctl daemon-reload',
        refreshonly => true,
    }

    service { 'puppet_boot_run':
        enable   => true,
        provider => 'systemd',
        require  => [
            File['/etc/systemd/system/puppet_boot_run.service'],
            Exec['Reload systemd'],
        ],
    }

}
