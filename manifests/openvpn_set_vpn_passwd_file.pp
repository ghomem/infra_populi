# @summary Defines one script with which a user sets the password of several NetworkManager VPN connections at once.
#
# Installs the script at file_path (the title by default), owned by file_owner; it sets the password of each connection
# named in vpn_list. Needs kdialog and nmcli on the machine; this define installs neither.
#
# Module dependencies: none.
define infra_populi::openvpn_set_vpn_passwd_file(

    # vpn_list is an array containing the name of the configured connections
    # vpn names should not have spaces
    Array $vpn_list = [],
    $file_owner = 'root',
    $file_path = $title
){

    file { $file_path:
        mode    => '0755',
        owner   => $file_owner,
        group   => $file_owner,
        content => template('infra_populi/openvpn/set_vpn_passwd.sh.erb'),
    }
}
