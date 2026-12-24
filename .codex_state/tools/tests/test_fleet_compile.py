"""fleet_compile.sh and fleet_compile_filter.py (HQ 2026-12-15 (5) item 2): the fleet compile on the lab master.
Synthetic fixtures only (p8test names); nothing is sent to the lab here."""
import base64
import io
import json
import re
import subprocess
import sys
import tarfile

from conftest import TOOLS

FILTER = str(TOOLS / "fleet_compile_filter.py")
SCRIPT = str(TOOLS / "fleet_compile.sh")
GUARD = str(TOOLS / "hooks" / "lab_ssh_guard.py")
CERT = "p8test-node7.example.invalid"


def filt(*args, **kw):
    return subprocess.run([sys.executable, FILTER, *map(str, args)], capture_output=True, text=True, **kw)


def public(tmp_path):
    p = tmp_path / "public.json"
    p.write_text(json.dumps({"modules": ["infra_populi", "firewall", "stdlib", "meaningful_puppet"],
                             "variables": ["localdir"],
                             "vocabulary": ["evaluation", "error", "operator", "is", "not", "applicable", "to", "an",
                                            "undef", "value", "at", "for", "a", "while", "evaluating", "resource",
                                            "statement", "class", "parameter", "expects", "of", "type", "or", "string",
                                            "got", "integer"]}))
    n = tmp_path / "names.json"
    n.write_text(json.dumps([CERT, "p8test-node7", "192.0.2.77", "example.invalid"]))
    return p, n


def one(tmp_path, err, rc=1, out=""):
    p, n = public(tmp_path)
    (tmp_path / "err").write_text(err)
    (tmp_path / "out").write_text(out)
    r = filt("one", "m007", "openvox8", rc, tmp_path / "out", tmp_path / "err", p, n)
    assert r.returncode == 0, r.stderr
    return r.stdout, json.loads(r.stdout)


E = "/etc/puppetlabs/code/environments/fleetcompile"


def test_a_failed_compile_keeps_whitelisted_fields_only_and_never_a_name_value_or_message(tmp_path):
    err = (f"\x1b[1;31mError: Evaluation Error: Error while evaluating a Function Call, cannot reach 'p8test-secret-value'"
           f" at 192.0.2.77 for {CERT} (file: {E}/modules/infra_populi/manifests/rsyslog_base.pp, line: 47, column: 5)"
           f" on node {CERT}\x1b[0m\n"
           f"Error: Could not find class ::p8test_site::thing for {CERT} (file: {E}/manifests/operations/{CERT}.pp,"
           f" line: 3, column: 3) on node {CERT}\n")
    raw, rec = one(tmp_path, err)
    for leak in (CERT, "p8test-node7", "192.0.2.77", "p8test-secret-value", "operations", "cannot reach"):
        assert leak not in raw
    assert rec["compiled"] is False and rec["label"] == "m007"
    assert {"kind": "fail() or function error", "what": "infra_populi",
            "where": "infra_populi/manifests/rsyslog_base.pp:47"} in rec["causes"]
    # HQ 2026-12-17 ruling 5: identifiers are printed, values are not
    assert {"kind": "unknown class", "what": "p8test_site::thing", "where": "node file:3"} in rec["causes"]


def test_variables_are_named_only_when_public_module_code_reads_them(tmp_path):
    err = "".join(f"Error: Evaluation Error: Unknown variable: '::{v}'. (file: {E}/manifests/adam/x.pp, line: {i}, column: 1)"
                  f" on node {CERT}\n" for i, v in enumerate(["p8testuser_pwd_hash", "localdir", "p8test_site_var"], 1))
    raw, rec = one(tmp_path, err)
    assert [c["what"] for c in rec["causes"]] == ["a Hashman user variable", "localdir",
                                                   "a site variable assigned nowhere in the copied code"]
    assert "p8testuser" not in raw and "p8test_site_var" not in raw


def test_an_unknown_parameter_names_the_type_and_the_parameter(tmp_path):
    err = (f"Error: Evaluation Error: Error while evaluating a Resource Statement, Firewall[100 p8test]: has no parameter"
           f" named 'action' (file: {E}/manifests/services/p8.pp, line: 9, column: 3) on node {CERT}\n")
    raw, rec = one(tmp_path, err)
    assert rec["causes"] == [{"kind": "unknown parameter", "what": "firewall action", "where": "node file:9"}]
    assert "100 p8test" not in raw


def test_a_parameter_type_mismatch_names_the_class_and_parameter(tmp_path):
    err = (f"Error: Evaluation Error: Error while evaluating a Resource Statement, Class[Infra_populi::Ssh_secure]:"
           f" parameter 'port' expects an Integer value, got String (file: {E}/manifests/common.pp, line: 2) on node {CERT}\n")
    _, rec = one(tmp_path, err)
    assert rec["causes"] == [{"kind": "parameter type mismatch", "what": "infra_populi::ssh_secure port",
                              "where": "common.pp:2"}]


def test_an_unrecognised_error_keeps_only_puppets_own_words(tmp_path):
    err = (f"Error: Evaluation Error: Operator [] is not applicable to an Undef Value at p8testhost.example.invalid "
           f"for 'p8test-value' p8test_site_var 10.1.2.3 (file: {E}/manifests/adam/{CERT}.pp, line: 24) on node {CERT}\n"
           f"Error: Try 'puppet help catalog compile' for usage\n")
    raw, rec = one(tmp_path, err)
    assert rec["causes"] == [{"kind": "other", "where": "node file:24", "what":
                              "Evaluation Error : Operator [ ] is not applicable to an Undef Value at … for <value> …"}]
    for leak in ("p8test-value", "p8testhost", "p8test_site_var", "adam", CERT):
        assert leak not in raw


def test_continuation_lines_join_their_error_and_the_call_wrapper_goes(tmp_path):
    err = (f"Error: Could not call 'compile' on 'catalog': Evaluation Error: Error while evaluating a Resource Statement,"
           f" Class[P8test_site]:\n  parameter 'p8test' expects a value of type Undef or String, got Integer on node {CERT}\n")
    raw, rec = one(tmp_path, err)
    assert rec["causes"] == [{"kind": "parameter type mismatch", "what": "p8test_site p8test", "where": "-"}]
    err = f"Error: Could not call 'compile' on 'catalog': Evaluation Error: p8test odd:\n  Undef Value at p8testhost on node {CERT}\n"
    raw, rec = one(tmp_path, err)
    assert rec["causes"] == [{"kind": "other", "where": "-", "what": "Evaluation Error : … : Undef Value at …"}]
    assert "p8testhost" not in raw


def test_the_closing_line_alone_is_reported_as_such(tmp_path):
    _, rec = one(tmp_path, "Error: Try 'puppet help catalog compile' for usage\n")
    assert rec["causes"] == [{"kind": "closing line", "what": "-", "where": "-"}]


def test_a_compiled_catalog_gives_its_count_and_module_classes(tmp_path):
    cat = {"tags": [], "classes": ["settings", "infra_populi::node_base", "infra_populi::ssh_secure", "p8test_site"],
           "resources": [{"type": "Class"}, {"type": "File"}, {"type": "Package"}]}
    _, rec = one(tmp_path, "", rc=0, out="Notice: x\n" + json.dumps(cat))
    assert rec["compiled"] and rec["resources"] == 3
    assert rec["classes"] == ["infra_populi::node_base", "infra_populi::ssh_secure"] and rec["causes"] == []


def test_the_three_fact_sets(tmp_path):
    (tmp_path / "plain.json").write_text(json.dumps({"os": {}, "networking": {}, "puppetversion": "8.24.2"}))
    (tmp_path / "full.json").write_text(json.dumps({"os": {}, "networking": {}, "puppetversion": "8.24.2",
                                                    "osfamily": "Debian", "operatingsystem": "Ubuntu"}))
    (tmp_path / "lab.json").write_text(json.dumps({"puppetversion": "8.24.2", "aio_agent_version": "8.24.2",
                                                   "service_provider": "systemd"}))
    values = {"service_provider": "debian", "os": {"family": "Debian", "name": "Ubuntu", "release": {"full": "22.04", "major": "22.04"},
                     "distro": {"codename": "jammy"}, "architecture": "amd64"},
              "osfamily": "Debian", "operatingsystem": "Ubuntu", "puppetversion": "5.5.22", "p8test_custom": "x",
              "hostname": "p8test-node7", "networking": {"ip": "192.0.2.77", "fqdn": CERT}}
    (tmp_path / "in.json").write_text(json.dumps({"name": CERT, "values": values}))
    r = filt("facts", tmp_path / "plain.json", tmp_path / "full.json", tmp_path / "lab.json", tmp_path / "in.json",
             tmp_path / "sets", CERT)
    assert r.returncode == 0 and r.stdout.strip() == "Debian"

    def load(s):
        text = (tmp_path / "sets" / s / "facts" / f"{CERT}.yaml").read_text()
        assert text.startswith("--- !ruby/object:Puppet::Node::Facts\n")
        return json.loads(re.search(r"^values: (.*)$", text, re.M).group(1))
    exp, ov8, u = load("exported"), load("openvox8"), load("ubuntu2604")
    assert exp["osfamily"] == "Debian" and exp["puppetversion"] == "5.5.22"
    assert "osfamily" not in ov8 and "operatingsystem" not in ov8 and ov8["p8test_custom"] == "x"
    assert ov8["puppetversion"] == "8.24.2"
    # pass 6: Puppet 5 reports service_provider debian on Ubuntu; an OpenVox 8 agent reports systemd
    assert exp["service_provider"] == "debian" and ov8["service_provider"] == "systemd" and u["service_provider"] == "systemd"
    assert u["os"]["release"]["full"] == "26.04" and u["os"]["distro"]["codename"] == "resolute"
    assert u["os"]["architecture"] == "amd64"
    for s in (exp, ov8, u):
        assert s["infra_populi_agent"]["ssldir"] == "/var/lib/puppet/ssl"
    names = json.loads((tmp_path / "sets" / "names.json").read_text())
    assert {CERT, "p8test-node7", "192.0.2.77"} <= set(names)


def test_a_redhat_machine_has_no_ubuntu_set(tmp_path):
    for f in ("plain", "full", "lab"):
        (tmp_path / f"{f}.json").write_text("{}")
    (tmp_path / "in.json").write_text(json.dumps({"values": {"os": {"family": "RedHat"}}}))
    r = filt("facts", *(tmp_path / f"{f}.json" for f in ("plain", "full", "lab", "in")), tmp_path / "sets", CERT)
    assert r.stdout.strip() == "RedHat"
    assert not (tmp_path / "sets" / "ubuntu2604").exists()
    assert (tmp_path / "sets" / "openvox8" / "facts" / f"{CERT}.yaml").exists()


def test_prep_lists_production_modules_the_lab_lacks(tmp_path):
    (tmp_path / "modules.txt").write_text("/etc/puppetlabs/code/environments/production/modules\n"
                                          "├── puppetlabs-stdlib (v4.25.1)\n└── p8test-extra (v1.2.3)\n")
    (tmp_path / "vars.txt").write_text("localdir\nBad-Name\n")
    (tmp_path / "lab" / "stdlib").mkdir(parents=True)
    (tmp_path / "vocab.txt").write_text("Error\nerror\nnode\nx\n")
    r = filt("prep", tmp_path / "modules.txt", tmp_path / "vars.txt", tmp_path / "vocab.txt", tmp_path / "public.json",
             tmp_path / "missing.txt", tmp_path / "lab")
    assert r.returncode == 0, r.stderr
    pub = json.loads((tmp_path / "public.json").read_text())
    assert pub["modules"] == ["extra", "stdlib"] and pub["variables"] == ["localdir"]
    assert pub["vocabulary"] == ["a", "error", "node"]
    assert (tmp_path / "missing.txt").read_text().strip() == "p8test-extra 1.2.3"


def test_the_report_has_a_table_per_fact_set_and_groups_causes(tmp_path):
    cause = {"kind": "unknown parameter", "what": "firewall action", "where": "node file:9"}
    recs = [{"label": "m001", "set": "exported", "compiled": True, "resources": 10, "classes": ["infra_populi::node_base"], "causes": []},
            {"label": "m002", "set": "exported", "compiled": False, "resources": None, "classes": [], "causes": [cause]},
            {"label": "m001", "set": "openvox8", "compiled": False, "resources": None, "classes": [], "causes": [cause]}]
    (tmp_path / "r.jsonl").write_text("\n".join(json.dumps(r) for r in recs) + "\n")
    out = filt("report", tmp_path / "r.jsonl").stdout
    assert out.startswith("COMPILE RESULTS\nmachines: 2")
    assert "compiled 1 of 2" in out and "| m002 | NO | - | 0 | unknown parameter: firewall action @ node file:9 |" in out
    assert "| unknown parameter | firewall action | node file:9 | 1 | m002 |" in out
    assert "| infra_populi::node_base | 1 |" in out


def test_usage(tmp_path):
    assert filt().returncode == 2 and filt("one", "x").returncode == 2


# ---------------------------------------------------------------- the runner (laptop side, nothing sent)
def git_repo(path, files):
    path.mkdir(parents=True)
    for rel, text in files.items():
        (path / rel).parent.mkdir(parents=True, exist_ok=True)
        (path / rel).write_text(text)
    env = {"GIT_AUTHOR_NAME": "p8", "GIT_AUTHOR_EMAIL": "p8@invalid", "GIT_COMMITTER_NAME": "p8",
           "GIT_COMMITTER_EMAIL": "p8@invalid", "PATH": "/usr/bin:/bin", "HOME": str(path)}
    for cmd in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "p8"]):
        subprocess.run(["git", "-C", str(path), *cmd], check=True, env=env, capture_output=True)


def build(tmp_path, extra=None):
    git_repo(tmp_path / "nodes", {**(extra or {}),
        "common.pp": "$p8test_site = 'p8test-keep'\n$p8test_admin_password = [\n  'p8test-secret-1',\n  'p8test-secret-2',\n]\n"
                     "$p8test_port = 22\n$p8test_host_keys = {\n  'p8test-a' => 'p8test-secret-3',\n  'p8test-b' => ['p8test-secret-4', {'x' => 1}],\n}\n",
        "operations/p8test-node1.pp": "node 'p8test-node1.example.invalid' {\n  include passwd_common\n"
                                      "  class { 'passwd_p8test': p8test_sudoers => true,\n    p8test_more => [1] }\n"
                                      "  class { 'puppet_infrastructure::ssh_secure': }\n  $u = $::p8testuser_pwd_hash\n}\n",
        "deleted/p8test-old.pp": "node 'p8test-old' {}\n",
        "tests/p8test-t.pp": "node 'p8test-t' {}\n",
        "passwd/passwd_common.pp": "class passwd_common { p8test_never_read }\n",
    })
    git_repo(tmp_path / "company", {"manifests/meaningful_desktop.pp":
                                    "class meaningful_puppet::meaningful_desktop {\n  include puppet_infrastructure::packages_base\n}\n",
                                    "templates/hosts.epp": "<%= file('meaningful_puppet/p8test_generated') %>\n",
                                    "files/p8test_tracked": "x\n"})
    remote = tmp_path / "remote.sh"
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), "P8_FLEET_DIR": str(tmp_path / "nodes"),
           "P8_COMPANY_DIR": str(tmp_path / "company")}
    r = subprocess.run(["bash", SCRIPT, "--print-remote", str(remote)], capture_output=True, text=True, env=env)
    return r, remote


def env_members(remote):
    text = remote.read_text()
    b64 = text.split("<<'P8_ENV_B64' | tar -C \"$E\" -xzf - --no-same-owner\n", 1)[1].split("\nP8_ENV_B64\n", 1)[0]
    with tarfile.open(fileobj=io.BytesIO(base64.b64decode(b64))) as t:
        return {m.name.lstrip("./"): t.extractfile(m).read().decode(errors="replace") for m in t.getmembers() if m.isfile()}


def test_the_environment_holds_the_filtered_converted_node_files_and_stand_ins(tmp_path):
    r, remote = build(tmp_path)
    assert r.returncode == 0, r.stderr
    m = env_members(remote)
    node = m["manifests/operations/p8test-node1.pp"]
    assert "infra_populi::ssh_secure" in node and "puppet_infrastructure" not in node
    assert not any(k.startswith(("manifests/deleted", "manifests/tests", "manifests/passwd")) for k in m)
    assert "p8test_never_read" not in remote.read_text()
    assert "infra_populi::packages_base" in m["modules/meaningful_puppet/manifests/meaningful_desktop.pp"]
    assert "modules/infra_populi/metadata.json" in m
    assert m["modules/meaningful_puppet/files/p8test_generated"] == "" and m["modules/meaningful_puppet/files/p8test_tracked"] == "x\n"
    stand = m["manifests/zz_p8fleet_standins.pp"]
    assert "class passwd_common () {}" in stand
    assert "class passwd_p8test ($p8test_more = undef, $p8test_sudoers = undef) {}" in stand and "$p8testuser_pwd_hash = 'p8-placeholder'" in stand
    assert "modulepath = modules:site-modules:/etc/puppetlabs/code/environments/production/modules" in m["environment.conf"]
    # HQ 2026-12-17 ruling 5: the draft site Puppetfile, installed by r10k into this environment only
    assert "mod 'puppetlabs-postgresql'" in m["site_Puppetfile"]
    # HQ 2026-12-19 (5) item 5: recursive_file_permissions 0.6.2 tested as it is, in the fleet compile only
    assert "mod 'npwalker-recursive_file_permissions', '0.6.2'" in m["site_Puppetfile"]


def test_common_pp_secret_looking_values_are_placeholders_of_their_shape(tmp_path):
    _, remote = build(tmp_path)
    common = env_members(remote)["manifests/common.pp"]
    assert "p8test-secret" not in common
    assert "$p8test_admin_password = [\n  'p8-scrubbed',\n  'p8-scrubbed',\n]" in common
    assert "$p8test_site = 'p8test-keep'" in common and "$p8test_port = 22" in common
    keys = common.split("$p8test_host_keys = ", 1)[1]
    assert keys.startswith("{\n  'p8test-a' => 'p8-scrubbed',\n  'p8test-b' => ['p8-scrubbed', {'x' => 0}],\n}")


def test_the_laptop_side_prints_counts_only(tmp_path):
    r, _ = build(tmp_path)
    assert "node files: 1; common.pp: 2 secret-looking value(s) replaced; stand-ins: 2 passwd-layer class(es) (0 not named passwd*), " \
           "1 Hashman variable(s), 1 meaningful_puppet file(s) its repository lacks (empty); 0 class(es) named like a node statement renamed " \
           "with _config (cutover row 26); 0 class(es) named like a node statement left without a stand-in" in r.stdout
    for leak in ("p8test-node1", "operations", "p8testuser", "p8test-secret"):
        assert leak not in r.stdout + r.stderr


def test_the_passwd_stand_in_gets_the_required_users_on_the_master_unprinted(tmp_path):
    _, remote = build(tmp_path)
    text = remote.read_text()
    assert "r10k puppetfile install --puppetfile \"$E/site_Puppetfile\" --moduledir \"$E/site-modules\"" in text
    assert "user(s) the node files require, declared (names not printed)" in text
    # pass 7: a title held in a variable assigned a literal (same file or common.pp) is resolved too
    assert "a title held in a variable assigned a literal" in text


def test_a_node_files_firewall_action_is_converted_before_sending(tmp_path):
    r, remote = build(tmp_path, extra={"operations/p8test-fw.pp": "node 'p8test-fw' {\n  firewall { '100 p8test':"
                                       " proto => 'tcp', dport => 22, action => 'accept' }\n}\n"})
    assert r.returncode == 0, r.stderr
    assert "jump => 'accept'" in env_members(remote)["manifests/operations/p8test-fw.pp"]


def test_the_remote_script_passes_the_detach_guard_and_always_removes_the_data(tmp_path):
    _, remote = build(tmp_path)
    g = subprocess.run([sys.executable, GUARD, "--detaches", "sudo -n bash -s", str(remote)], capture_output=True, text=True)
    assert g.returncode != 0, f"the guard would refuse: {g.stdout}"
    text = remote.read_text()
    assert "trap cleanup EXIT" in text and 'rm -rf "$E" "$F"' in text
    assert 'if [ -e "$E" ] || [ -e "$F" ]; then echo "REMOVAL FAILED' in text
    assert "--environment fleetcompile" in text and "puppet apply" not in text and "puppet agent" not in text


def test_bad_arguments_are_refused(tmp_path):
    r = subprocess.run(["bash", SCRIPT, "--bogus"], capture_output=True, text=True)
    assert r.returncode == 2


def test_a_missing_resource_and_a_lookup_key_are_named_by_identifiers_only(tmp_path):
    err = (f"Error: Could not find resource 'Service[openvpn-server@p8test-secret]' in parameter 'notify' "
           f"(file: {E}/modules/infra_populi/manifests/openvpn_server.pp, line: 125) on node {CERT}\n"
           f"Error: Function lookup() did not find a value for the name 'p8test::relay_host' "
           f"(file: {E}/manifests/adam/x.pp, line: 7) on node {CERT}\n")
    raw, rec = one(tmp_path, err)
    assert {"kind": "missing resource", "what": "Service (in notify)", "where": "infra_populi/manifests/openvpn_server.pp:125"} in rec["causes"]
    assert {"kind": "Hiera lookup without value", "what": "p8test::relay_host", "where": "node file:7"} in rec["causes"]
    assert "p8test-secret" not in raw


def test_the_last_guard_replaces_whole_words_only(tmp_path):
    p, _ = public(tmp_path)
    n = tmp_path / "names.json"
    n.write_text(json.dumps(["vpn"]))
    (tmp_path / "err").write_text(f"Error: Unknown function: 'vpn' (file: {E}/modules/infra_populi/manifests/openvpn_server.pp, line: 9)\n")
    (tmp_path / "out").write_text("")
    r = filt("one", "m018", "exported", 1, tmp_path / "out", tmp_path / "err", p, n)
    rec = json.loads(r.stdout)
    assert rec["causes"] == [{"kind": "unknown function", "what": "m018", "where": "infra_populi/manifests/openvpn_server.pp:9"}]


def test_every_undefined_top_level_class_gets_a_stand_in_and_namespaced_ones_do_not(tmp_path):
    # pass 8: the site's passwd/ layer defines classes not named passwd* too; a namespaced class no module defines
    # (a stale meaningful_puppet) stays a real error
    r, remote = build(tmp_path, extra={"operations/p8test-two.pp": "node 'p8test-two' {\n  include p8test_site_users\n"
                                       "  include meaningful_puppet::p8test_missing\n}\n"})
    assert r.returncode == 0, r.stderr
    stand = env_members(remote)["manifests/zz_p8fleet_standins.pp"]
    assert "class p8test_site_users () {}" in stand and "p8test_missing" not in stand
    assert "(1 not named passwd*)" in r.stdout


def test_a_class_named_like_a_node_statement_is_renamed_with_config_and_gets_its_stand_in(tmp_path):
    # pass 9: OpenVox 8 refuses a class and a node of the same name in one environment; HQ 2026-12-19 (5) item 4: the
    # class is renamed by adding _config (cutover row 26), the node statement stays, and the class gets its stand-in
    r, remote = build(tmp_path, extra={"operations/p8test-clash.pp": "node 'p8testclash' {\n  include p8testclash\n}\n"})
    assert r.returncode == 0, r.stderr
    m = env_members(remote)
    assert "node 'p8testclash' {\n  include p8testclash_config\n}" in m["manifests/operations/p8test-clash.pp"]
    stand = m["manifests/zz_p8fleet_standins.pp"]
    assert "class p8testclash_config () {}" in stand and "class p8testclash (" not in stand
    assert "1 class(es) named like a node statement renamed with _config" in r.stdout
    assert "0 class(es) named like a node statement left without a stand-in" in r.stdout
    assert "p8testclash" not in r.stdout


def test_a_modules_main_class_gets_no_stand_in(tmp_path):
    # pass 10: a stand-in for `gitlab` (the site Puppetfile's module) shadowed the module's own class
    r, remote = build(tmp_path, extra={"operations/p8test-gl.pp": "node 'p8test-gl' {\n  class { 'gitlab': }\n  include firewall\n}\n"})
    assert r.returncode == 0, r.stderr
    stand = env_members(remote)["manifests/zz_p8fleet_standins.pp"]
    assert "class gitlab" not in stand and "class firewall" not in stand


def test_an_undefined_variable_is_classified_without_its_name(tmp_path):
    p, n = public(tmp_path)
    pub = json.loads(p.read_text())
    pub["common_vars"] = ["p8test_common_var"]
    p.write_text(json.dumps(pub))
    (tmp_path / "factnames.json").write_text(json.dumps(["p8test_fact"]))
    err = "".join(f"Error: Evaluation Error: Unknown variable: '{v}'. (file: {E}/manifests/adam/x.pp, line: {i}) on node {CERT}\n"
                  for i, v in enumerate(["p8test_common_var", "p8test_fact", "p8test_orphan"], 1))
    (tmp_path / "err").write_text(err)
    (tmp_path / "out").write_text("")
    r = filt("one", "m056", "exported", 1, tmp_path / "out", tmp_path / "err", p, n)
    rec = json.loads(r.stdout)
    assert [c["what"] for c in rec["causes"]] == ["a site variable assigned in common.pp",
                                                   "a fact name (legacy or absent in this set)",
                                                   "a site variable assigned nowhere in the copied code"]
    assert "p8test_common_var" not in r.stdout and "p8test_orphan" not in r.stdout


# ---------------------------------------------------------------- the site's Splunk keys (HQ 2026-12-19 (5) item 1)
def test_splunk_key_forms_expand_per_machine_with_placeholders_of_their_shape(tmp_path):
    forms = ["adam::splunk_hec::token", "${clientcert}::splunk_hec::tokens", "${::hostname}::splunk_hec::token",
             "${facts['networking']['fqdn']}::splunk_hec::token", "${p8test_nowhere}::splunk_hec::token"]
    (tmp_path / "forms.json").write_text(__import__("json").dumps(forms))
    (tmp_path / "in.json").write_text(__import__("json").dumps(
        {"name": "p8test-a.example.invalid", "values": {"hostname": "p8test-a", "networking": {"fqdn": "p8test-a.example.invalid"}}}))
    out = tmp_path / "ph.yaml"
    for cert in ("p8test-a.example.invalid", "p8test-b.example.invalid"):
        assert filt("placeholders", str(tmp_path / "forms.json"), str(tmp_path / "in.json"), cert, str(out)).returncode == 0
    data = __import__("json").loads(out.read_text())
    assert data["adam::splunk_hec::token"] == "p8fleet-placeholder-token"
    assert data["p8test-a.example.invalid::splunk_hec::tokens"] == ["p8fleet-placeholder-token"]
    assert data["p8test-b.example.invalid::splunk_hec::tokens"] == ["p8fleet-placeholder-token"]
    assert data["p8test-a::splunk_hec::token"] == "p8fleet-placeholder-token"
    assert data["p8test-a.example.invalid::splunk_hec::token"] == "p8fleet-placeholder-token"
    assert not any("p8test_nowhere" in k or k.startswith("::") for k in data)  # a variable the machine lacks: skipped
    assert filt("placeholders", "x").returncode == 2


def test_the_splunk_forms_go_to_the_master_and_the_hiera_level_is_added_there(tmp_path):
    r, remote = build(tmp_path, extra={"operations/p8test-splunk.pp":
                                       "node 'p8test-splunk' {\n  $t = lookup(\"${clientcert}::splunk_hec::tokens\")\n"
                                       "  $s = lookup('adam::splunk_hec::token')\n  $o = lookup('p8test::other::token')\n}\n"})
    assert r.returncode == 0, r.stderr
    forms = __import__("json").loads(env_members(remote)["p8fleet_splunk_forms.json"])
    assert forms == ["${clientcert}::splunk_hec::tokens", "adam::splunk_hec::token"]
    assert "Splunk keys: 2 lookup form(s) get placeholder values on the master" in r.stdout and "adam" not in r.stdout
    text = remote.read_text()
    assert '"path" => "p8fleet_placeholders.yaml"' in text and 'h["hierarchy"] = Array(h["hierarchy"]) + [' in text
    assert 'filter.py" placeholders "$E/p8fleet_splunk_forms.json" "$W/in.json" "$cert" "$E/p8fleet_placeholders.yaml"' in text


def test_a_stand_in_never_declares_name_title_or_a_metaparameter(tmp_path):
    # the final pass, 2026-12-24: a renamed class declared with `name =>` got `$name = undef`, a syntax error that
    # stopped every machine
    r, remote = build(tmp_path, extra={"operations/p8test-meta.pp":
                                       "node 'p8testmeta' {\n  class { 'p8testmeta':\n    name => 'x',\n    p8test_ok => 1,\n"
                                       "    require => Class['passwd_common'],\n    stage => 'main',\n    tag => 'p8',\n  }\n}\n"})
    assert r.returncode == 0, r.stderr
    stand = env_members(remote)["manifests/zz_p8fleet_standins.pp"]
    assert "class p8testmeta_config ($p8test_ok = undef) {}" in stand
