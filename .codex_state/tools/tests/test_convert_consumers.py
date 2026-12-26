"""Consumer conversion for the module rename, on synthetic fixtures only (HQ rulings on round 9 "E. Phase 2 rename";
HQ review of the behaviour suite, ruling 8): no real consumer repository, Hiera or Hashman data is ever read here."""
import subprocess
import sys

from conftest import TOOLS

TOOL = str(TOOLS.parents[1] / "util" / "convert_consumers.py")  # shipped in util/ (HQ 2026-12-26 item 11)


def run(*args):
    return subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)


def fixtures(root):
    """A synthetic site: node definitions, Hiera with automatic parameter keys and a localdir, a Hashman-generated
    declaration file, an operator params directory named with the module prefix, and a file it must not touch."""
    (root / "nodes").mkdir(parents=True)
    (root / "nodes" / "p8test-web.pp").write_text(
        "node 'p8test-web.example.invalid' {\n  include puppet_infrastructure::node_base\n"
        "  class { 'puppet_infrastructure::nginx_frontend': domain => 'p8test.example.invalid' }\n"
        "  include meaningful_puppet::meaningful_desktop\n"
        "  Class['Puppet_infrastructure::ssl_base'] -> Service['nginx']\n}\n")
    (root / "data").mkdir()
    (root / "data" / "common.yaml").write_text(
        "filesystem::localdir: /opt/puppet-infrastructure\n"
        "puppet_infrastructure::openvpn_server::local: '203.0.113.50'\nclasses:\n  - puppet_infrastructure::sync\n")
    (root / "hashman").mkdir()
    (root / "hashman" / "users.pp").write_text("  puppet_infrastructure::user        { 'p8testuser': uid => 2001 }\n")
    (root / "params" / "for" / "puppet_infrastructure::nginx_frontend").mkdir(parents=True)
    (root / "params" / "puppet_infrastructure::ssh_secure.json").write_text('{"port": 22}\n')
    (root / "params" / "for" / "puppet_infrastructure::nginx_frontend" / "puppet_infrastructure::ssl_base.json") \
        .write_text("{}\n")
    (root / "README").write_text("a site for p8test\n")


def test_check_lists_every_leftover_before_the_conversion(tmp_path):
    fixtures(tmp_path)
    p = run("check", str(tmp_path))
    assert p.returncode == 1 and "CONVERSION CHECK FAIL" in p.stdout
    assert "nodes/p8test-web.pp:2: names the old module" in p.stdout
    assert "params/puppet_infrastructure::ssh_secure.json: named with the old name" in p.stdout


def test_convert_renames_every_form_and_every_name_and_leaves_the_rest(tmp_path):
    fixtures(tmp_path)
    p = run("convert", str(tmp_path), "--to", "infra_populi")
    assert p.returncode == 0, p.stdout + p.stderr
    node = (tmp_path / "nodes" / "p8test-web.pp").read_text()
    assert "include infra_populi::node_base" in node and "class { 'infra_populi::nginx_frontend'" in node
    assert "Class['Infra_populi::ssl_base']" in node and "include meaningful_puppet::meaningful_desktop" in node
    assert (tmp_path / "data" / "common.yaml").read_text() == (
        "filesystem::localdir: /opt/infra-populi\ninfra_populi::openvpn_server::local: '203.0.113.50'\n"
        "classes:\n  - infra_populi::sync\n")
    assert "infra_populi::user        { 'p8testuser'" in (tmp_path / "hashman" / "users.pp").read_text()
    assert (tmp_path / "params" / "infra_populi::ssh_secure.json").read_text() == '{"port": 22}\n'
    assert (tmp_path / "params" / "for" / "infra_populi::nginx_frontend" / "infra_populi::ssl_base.json").is_file()
    assert (tmp_path / "README").read_text() == "a site for p8test\n"
    assert run("check", str(tmp_path)).returncode == 0
    again = run("convert", str(tmp_path), "--to", "infra_populi")  # idempotent
    assert "changed 0 file(s)" in again.stdout


def test_dry_run_changes_nothing(tmp_path):
    fixtures(tmp_path)
    before = sorted(str(p) for p in tmp_path.rglob("*"))
    p = run("convert", str(tmp_path), "--to", "infra_populi", "--dry-run")
    assert "rename params/puppet_infrastructure::ssh_secure.json" in p.stdout and "would change" in p.stdout
    assert sorted(str(p) for p in tmp_path.rglob("*")) == before
    assert run("check", str(tmp_path)).returncode == 1


def test_a_conversion_to_the_old_name_is_refused(tmp_path):
    fixtures(tmp_path)
    p = run("convert", str(tmp_path), "--to", "puppet_infrastructure")
    assert p.returncode == 2 and "REFUSED" in p.stdout


def test_a_target_name_that_exists_is_refused(tmp_path):
    fixtures(tmp_path)
    (tmp_path / "params" / "infra_populi::ssh_secure.json").write_text("{}\n")
    node = (tmp_path / "nodes" / "p8test-web.pp").read_text()
    p = run("convert", str(tmp_path), "--to", "infra_populi")
    assert p.returncode != 0 and "exists; nothing converted" in (p.stdout + p.stderr)
    assert (tmp_path / "nodes" / "p8test-web.pp").read_text() == node  # nothing half-converted


def mysql_site(root, node_text, hiera_text=None):
    (root / "nodes").mkdir(parents=True, exist_ok=True)
    (root / "nodes" / "p8test-db.pp").write_text(node_text)
    if hiera_text is not None:
        (root / "data").mkdir(exist_ok=True)
        (root / "data" / "common.yaml").write_text(hiera_text)


def test_mysql_server_with_the_old_api_becomes_mariadb_server_and_check_fails_until_then(tmp_path):
    # HQ 2026-12-15 (3) ruling 1 (F2): release-0.9.10's mysql_server is mariadb_server from 874f854 on
    mysql_site(tmp_path, "node 'p8test-db.example.invalid' {\n"
               "  class { 'puppet_infrastructure::mysql_server':\n    root_pw => 'p8test-secret-value',\n"
               "    rw_user => 'p8testrw',\n    rw_hash => '*P8TEST',\n    custom_mariadb_configs => {},\n  }\n"
               "  Class['puppet_infrastructure::mysql_server'] -> Service['p8test']\n}\n")
    before = run("check", str(tmp_path))
    assert before.returncode == 1
    assert ("nodes/p8test-db.pp:2: mysql_server declared with the old API (parameters seen: custom_mariadb_configs, "
            "root_pw, rw_hash, rw_user): it is mariadb_server now") in before.stdout
    p = run("convert", str(tmp_path), "--to", "infra_populi")
    assert p.returncode == 0, p.stdout + p.stderr
    node = (tmp_path / "nodes" / "p8test-db.pp").read_text()
    assert "class { 'infra_populi::mariadb_server':" in node
    assert "Class['infra_populi::mariadb_server'] -> Service['p8test']" in node and "mysql_server" not in node
    assert "p8test-secret-value" not in p.stdout and "P8TEST" not in p.stdout  # names only, never values
    assert "nodes/p8test-db.pp:2: mysql_server -> mariadb_server (the old API)" in p.stdout
    assert run("check", str(tmp_path)).returncode == 0
    assert "changed 0 file(s)" in run("convert", str(tmp_path), "--to", "infra_populi").stdout  # idempotent


def test_mysql_server_with_the_new_api_is_left_alone(tmp_path):
    text = ("node 'p8test-db.example.invalid' {\n  class { 'infra_populi::mysql_server':\n    root_pw => 'x',\n"
            "    ssl_chain => 'c', ssl_key => 'k', ssl_cert => 'p', base_dir => '/srv',\n  }\n}\n")
    mysql_site(tmp_path, text, "infra_populi::mysql_server::version: '8.0'\n")
    assert run("check", str(tmp_path)).returncode == 0
    run("convert", str(tmp_path), "--to", "infra_populi")
    assert (tmp_path / "nodes" / "p8test-db.pp").read_text() == text
    assert (tmp_path / "data" / "common.yaml").read_text() == "infra_populi::mysql_server::version: '8.0'\n"


def test_an_include_takes_its_api_from_hiera_and_the_keys_move_with_it(tmp_path):
    mysql_site(tmp_path, "node 'p8test-db.example.invalid' {\n  include puppet_infrastructure::mysql_server\n}\n",
               "puppet_infrastructure::mysql_server::root_pw: 'p8test-secret-value'\n"
               "puppet_infrastructure::mysql_server::ro_user: 'p8testro'\n")
    assert "mysql_server declared with the old API" in run("check", str(tmp_path)).stdout
    p = run("convert", str(tmp_path), "--to", "infra_populi")
    rule = [line for line in p.stdout.splitlines() if "mariadb_server" in line]
    assert rule and not any("p8test-secret-value" in line for line in rule)
    assert "include infra_populi::mariadb_server" in (tmp_path / "nodes" / "p8test-db.pp").read_text()
    assert (tmp_path / "data" / "common.yaml").read_text() == (
        "infra_populi::mariadb_server::root_pw: 'p8test-secret-value'\ninfra_populi::mariadb_server::ro_user: 'p8testro'\n")
    assert run("check", str(tmp_path)).returncode == 0


def test_an_include_without_any_parameter_seen_is_the_old_api(tmp_path):
    # the new class requires ssl_chain, ssl_key, ssl_cert and base_dir: without them it cannot compile
    mysql_site(tmp_path, "node 'p8test-db.example.invalid' {\n  include infra_populi::mysql_server\n}\n")
    assert run("check", str(tmp_path)).returncode == 1
    run("convert", str(tmp_path), "--to", "infra_populi")
    assert "include infra_populi::mariadb_server" in (tmp_path / "nodes" / "p8test-db.pp").read_text()


def test_parameters_of_both_apis_are_refused_and_left_unchanged(tmp_path):
    text = ("node 'p8test-db.example.invalid' {\n  class { 'infra_populi::mysql_server':\n"
            "    root_pw => 'x', rw_user => 'u', base_dir => '/srv',\n  }\n}\n")
    mysql_site(tmp_path, text)
    c = run("check", str(tmp_path))
    assert c.returncode == 1 and "parameters of both APIs (base_dir, root_pw, rw_user): decide by hand" in c.stdout
    run("convert", str(tmp_path), "--to", "infra_populi")
    assert (tmp_path / "nodes" / "p8test-db.pp").read_text() == text


def test_a_root_pw_key_stays_with_a_new_api_declaration(tmp_path):
    text = ("node 'p8test-db.example.invalid' {\n  class { 'infra_populi::mysql_server':\n"
            "    ssl_chain => 'c', ssl_key => 'k', ssl_cert => 'p', base_dir => '/srv',\n  }\n}\n")
    mysql_site(tmp_path, text, "infra_populi::mysql_server::root_pw: 'x'\n")
    assert run("check", str(tmp_path)).returncode == 0
    run("convert", str(tmp_path), "--to", "infra_populi")
    assert (tmp_path / "data" / "common.yaml").read_text() == "infra_populi::mysql_server::root_pw: 'x'\n"


def test_quiet_prints_counts_only_never_a_line_a_value_or_a_name(tmp_path):
    # HQ 2026-12-15 (3), the compile run: production Hiera is converted on the lab master; its per-node files are named
    # by certname, so neither a line nor a file name may be printed
    fixtures(tmp_path)
    (tmp_path / "data" / "nodes").mkdir()
    (tmp_path / "data" / "nodes" / "p8test-host.example.invalid.yaml").write_text(
        "puppet_infrastructure::mysql_server::rw_user: 'p8test-value'\n")
    c = run("check", str(tmp_path), "--quiet")
    assert c.returncode == 1 and c.stdout.count("\n") == 1 and c.stdout.startswith("CONVERSION CHECK FAIL: ")
    p = run("convert", str(tmp_path), "--to", "infra_populi", "--quiet")
    assert p.returncode == 0
    assert p.stdout.count("\n") == 1 and p.stdout.startswith("changed ")
    assert "p8test" not in p.stdout.replace(str(tmp_path), "")
    assert "infra_populi::mariadb_server::rw_user" in (
        tmp_path / "data" / "nodes" / "p8test-host.example.invalid.yaml").read_text()
    assert run("check", str(tmp_path), "--quiet").stdout.startswith("CONVERSION CHECK PASS")


# HQ 2026-12-17 ruling 5: the firewall type as the node files use it
FW = """node 'p8test-node' {
  firewall { '100 p8test web':
    proto  => 'tcp',
    dport  => [80, 443],
    action => 'accept',
  }
  firewall { '101 p8test one': proto => 'tcp', dport => 22, source => '192.0.2.1', action => accept }
  $action = 'keep'
  notify { 'p8test': message => $action }
  exec { 'p8test': command => '/bin/true', unless => '/bin/false' }
}
"""


def test_firewall_action_becomes_jump_inside_firewall_bodies_only(tmp_path):
    sys.path.insert(0, str(TOOLS.parents[1] / "util"))
    import convert_consumers as cc
    (tmp_path / "n.pp").write_text(FW)
    assert len(cc.firewall_problems(tmp_path)) == 2
    assert cc.firewall_convert(tmp_path, False) == 1
    out = (tmp_path / "n.pp").read_text()
    assert "    jump => 'accept'," in out and "source => '192.0.2.1', jump => accept }" in out
    assert "$action = 'keep'" in out and "message => $action" in out
    assert cc.firewall_problems(tmp_path) == []


def test_check_fails_on_a_firewall_action_left(tmp_path):
    (tmp_path / "n.pp").write_text(FW)
    p = subprocess.run([sys.executable, str(TOOL), "check", str(tmp_path), "--quiet"], capture_output=True, text=True,
                       env={**__import__("os").environ, "P8_MODULE_NAME": "infra_populi"})
    assert p.returncode == 1 and "2 leftover(s)" in p.stdout


# ---------------------------------------------------------------- the node-class rule (HQ 2026-12-19 (5) item 4)
CLASH = """node 'p8testclash' {
  include p8testclash
  class { 'p8testother': }
}
node 'p8test-web.example.invalid', 'p8testtwo' {
  require ::p8testtwo
  Class['p8testtwo'] -> Service['p8test']
  file { '/p8testclash': require => Class['p8testother'] }
}
"""
DEFS = """class p8testclash ($p8test = undef) {
  notify { 'p8testclash': }
}
class p8testclash_extra {}
class p8testother {}
"""


def test_a_class_named_like_a_node_statement_becomes_name_config_and_the_node_stays(tmp_path):
    sys.path.insert(0, str(TOOLS.parents[1] / "util"))
    import convert_consumers as cc
    (tmp_path / "nodes.pp").write_text(CLASH)
    (tmp_path / "defs.pp").write_text(DEFS)
    assert len(cc.node_class_problems(tmp_path)) == 4
    assert cc.node_class_convert(tmp_path, False) == 2
    nodes, defs = (tmp_path / "nodes.pp").read_text(), (tmp_path / "defs.pp").read_text()
    assert "node 'p8testclash' {" in nodes and "node 'p8test-web.example.invalid', 'p8testtwo' {" in nodes
    assert "  include p8testclash_config\n" in nodes and "  require ::p8testtwo_config\n" in nodes
    assert "Class['p8testtwo_config'] -> Service['p8test']" in nodes
    assert "class p8testclash_config ($p8test = undef) {" in defs
    # a class named like no node, a longer name, a resource title and a path are left alone
    assert "class { 'p8testother': }" in nodes and "Class['p8testother']" in nodes and "class p8testother {}" in defs
    assert "class p8testclash_extra {}" in defs and "notify { 'p8testclash': }" in defs and "file { '/p8testclash'" in nodes
    assert cc.node_class_problems(tmp_path) == []
    assert cc.node_class_convert(tmp_path, False) == 0


def test_check_fails_on_a_class_named_like_a_node_and_quiet_never_prints_the_name(tmp_path):
    (tmp_path / "nodes.pp").write_text(CLASH)
    env = {**__import__("os").environ, "P8_MODULE_NAME": "infra_populi"}
    p = subprocess.run([sys.executable, str(TOOL), "check", str(tmp_path), "--quiet"], capture_output=True, text=True, env=env)
    assert p.returncode == 1 and "3 leftover(s)" in p.stdout and "p8testclash" not in p.stdout
    p = subprocess.run([sys.executable, str(TOOL), "convert", str(tmp_path), "--to", "infra_populi", "--quiet"],
                       capture_output=True, text=True, env=env)
    assert p.returncode == 0 and "p8testclash" not in p.stdout + p.stderr
    p = subprocess.run([sys.executable, str(TOOL), "check", str(tmp_path), "--quiet"], capture_output=True, text=True, env=env)
    assert p.returncode == 0, p.stdout


def test_a_git_repositorys_own_data_is_never_touched_or_reported(tmp_path):
    # HQ 2026-12-25 (3), batch 1's lab check: convert rewrote .git/logs/HEAD and COMMIT_EDITMSG of the nodes checkout
    fixtures(tmp_path)
    git = tmp_path / ".git" / "logs" / "refs" / "heads"
    git.mkdir(parents=True)
    old = "commit: include puppet_infrastructure::node_base\n"
    for f in (tmp_path / ".git" / "COMMIT_EDITMSG", tmp_path / ".git" / "logs" / "HEAD", git / "master"):
        f.write_text(old)
    (tmp_path / ".git" / "puppet_infrastructure.d").mkdir()
    p = run("check", str(tmp_path))
    assert ".git" not in p.stdout
    p = run("convert", str(tmp_path), "--to", "infra_populi")
    assert p.returncode == 0, p.stdout + p.stderr
    assert (tmp_path / ".git" / "COMMIT_EDITMSG").read_text() == old and (git / "master").read_text() == old
    assert (tmp_path / ".git" / "puppet_infrastructure.d").is_dir() and ".git" not in p.stdout
    assert "infra_populi::node_base" in (tmp_path / "nodes" / "p8test-web.pp").read_text()
