# @summary Defines one NetworkManager OpenVPN connection, usable by one local user.
#
# Writes the connection's NetworkManager profile (remote, CA, VPN user name, cipher, password login, local_username
# only) and reloads NetworkManager's connections. Needs File[$ca_crt] declared elsewhere. The profile holds no
# password: infra_populi::openvpn_set_vpn_passwd_file installs a script that sets it.
#
# Module dependencies: puppetlabs-stdlib.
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
    # fqdn_uuid derives a stable version-5 UUID from the connection name.
    # $uuid="7b9a2c18-c9e6-4b33-851e-2a8d2d2d7c05"
    $uuid = fqdn_uuid($connection_name)

    # On Ubuntu after 24.04 (OpenVPN 2.7, NetworkManager-openvpn 1.12) the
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

