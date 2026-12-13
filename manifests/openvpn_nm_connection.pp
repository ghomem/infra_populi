# Puppet 8 migration: configure NetworkManager OpenVPN connections; UUID function per HQ ck1 ruling 3. Plus one local change (policy B; rules/local_changes.md): #39: on Ubuntu after 24.04 the profile adds the configured cipher to OpenVPN 2.7's default data-ciphers.
# Module dependencies: puppetlabs-stdlib 9.7.0.
### Purpose ########
# Configure OpenVPN connections on Desktop clients

## Warnings ##
# This class has only been tested on LD7 machines
# This configuration does not include setup of passwords

# nm stands for Network Manager
define infra_populi::openvpn_nm_connection(

    $connection_name = $title,
    $vpn_username,
    $local_username,
    $remote, # server name or IP address
    $cipher = 'AES-256-CBC',
    $ca_crt, # absolute path of file

){

    $openvpn_keys_subdir = 'openvpn/keys'

    exec {"Reload Network Manager Connections: ${title}":
        name        => '/usr/bin/nmcli con reload',
        refreshonly => true,
    }

    # generate some random uuid here
    # fqdn_uuid derives a stable version-5 UUID from the connection name (HQ ck1 ruling 3).
    # $uuid="7b9a2c18-c9e6-4b33-851e-2a8d2d2d7c05"
    $uuid = fqdn_uuid($connection_name)

    # Local change #39 (HQ 2026-12-12 ruling 2): on Ubuntu after 24.04 (OpenVPN 2.7, NetworkManager-openvpn 1.12) the
    # client offers only OpenVPN's default data ciphers, so `cipher` no longer reaches the negotiation. The profile adds
    # the configured cipher to those defaults: a server offering better still negotiates better, as older clients did.
    $data_ciphers = ($facts['os']['name'] == 'Ubuntu' and versioncmp($facts['os']['release']['major'], '24.04') > 0) ? {
        true    => unique(['AES-256-GCM', 'AES-128-GCM', 'CHACHA20-POLY1305', $cipher]).join(':'),
        default => undef,
    }

    file { "/etc/NetworkManager/system-connections/${connection_name}":
        mode    => '0600',
        owner   => 'root',
        group   => 'root',
        content => template('infra_populi/openvpn/connection_file.erb'),
        notify  => Exec["Reload Network Manager Connections: ${title}" ],
        require => File[$ca_crt],
    }

}

