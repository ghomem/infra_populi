"""util/install-puppet-master.sh, its common.yaml template and the repository-root Puppetfile: static tests only.
No root, no network, nothing on the machine changes (every path tested here stops before the root check or renders
to stdout). Installs are tested in the lab rehearsal (a master built on a stock 26.04 cloud image).

The repository the template and the Puppetfile are checked against: $P8_REPO (default ~/work/infra_populi)."""
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]  # the repository (.codex_state/tools/tests -> repo)
SCRIPT = ROOT / "util" / "install-puppet-master.sh"
TEMPLATE = ROOT / "util" / "master" / "common.yaml.template"
PUPPETFILE = ROOT / "Puppetfile"
REPO = Path(os.environ.get("P8_REPO", str(ROOT)))
LOG = "/var/log/install-puppet-master.log"

ANSWERS = {
    "master_fqdn": "puppet.example.com",
    "domain": "example.com",
    "ntp_servers": "0.pool.ntp.org, 1.pool.ntp.org",
    "firewall_whitelist": "127.0.0.1 192.0.2.10",
    "hashman_company": "Example & Co",
    "hashman_mailfrom": '"Hashman Example <hashman@example.com>"',
    "hashman_team": "ops@example.com,p8testuser@example.com",
    "hashman_website": "https://www.example.com",
    "admin_user": "p8testuser",
    "admin_email": "p8testuser@example.com",
    "admin_name": "Test User",
    "admin_pubkey": "ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAABAQCp8test= p8testuser@example",
}
RELAY = {"relay_host": "smtp.example.com", "relay_port": "2525", "relay_origin": "mail.example.com",
         "relay_user": "p8test-relay"}


def run(*args, timeout=30):
    return subprocess.run(["bash", str(SCRIPT), *args], capture_output=True, text=True, timeout=timeout)


def write_answers(tmp_path, answers, extra_lines=()):
    p = tmp_path / "master.answers"
    p.write_text("# answers for the test\n" + "".join(f"{k}={v}\n" for k, v in answers.items())
                 + "".join(f"{line}\n" for line in extra_lines))
    return str(p)


def show(tmp_path, answers):
    return run("--show-common-yaml", "--answers", write_answers(tmp_path, answers), "--template", str(TEMPLATE))


def log_untouched():
    return not os.path.exists(LOG) or os.stat(LOG).st_mtime < time.time() - 5


# --- the script -----------------------------------------------------------------------------------------------------

def test_the_script_parses():
    assert subprocess.run(["bash", "-n", str(SCRIPT)]).returncode == 0


@pytest.mark.skipif(shutil.which("shellcheck") is None, reason="shellcheck is not installed")
def test_shellcheck_is_clean():
    p = subprocess.run(["shellcheck", str(SCRIPT)], capture_output=True, text=True)
    assert p.returncode == 0, p.stdout


def test_help_prints_the_usage_and_the_header_names_the_supported_releases():
    p = run("--help")
    assert p.returncode == 0 and "Usage:" in p.stdout and "--answers FILE" in p.stdout
    head = SCRIPT.read_text().split("\nLOG=")[0]
    assert "Ubuntu 26.04 and 24.04" in head and "/opt/puppetlabs/bin" in head and "secure_path" in head
    assert "/var/log/install-puppet-master.log" in head


def test_an_unknown_option_is_refused():
    p = run("--bogus")
    assert p.returncode == 1 and "Unknown option: --bogus" in p.stderr and "Usage:" in p.stdout


def test_an_option_without_its_value_is_refused():
    for opt in ("--answers", "--ref", "--repo", "--server-version"):
        p = run(opt)
        assert p.returncode == 1 and f"{opt} needs a value" in p.stderr


@pytest.mark.skipif(os.geteuid() == 0, reason="the root check needs a non-root caller")
def test_it_needs_root_and_changes_nothing_before_that_check(tmp_path):
    p = run("--answers", write_answers(tmp_path, ANSWERS))
    assert p.returncode == 1 and "Run this as root" in p.stderr
    assert log_untouched()
    p = run()
    assert p.returncode == 1 and "Run this as root" in p.stderr
    assert log_untouched()


# --- the answers file -----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("missing", sorted(ANSWERS))
def test_a_missing_required_answer_is_refused_by_name(tmp_path, missing):
    answers = {k: v for k, v in ANSWERS.items() if k != missing}
    p = run("--answers", write_answers(tmp_path, answers))
    assert p.returncode == 1 and f"The answer '{missing}' is missing" in p.stderr
    assert "Run this as root" not in p.stderr  # checked before the root check: nothing changed


def test_relay_answers_need_the_relay_user(tmp_path):
    p = run("--answers", write_answers(tmp_path, {**ANSWERS, "relay_host": "smtp.example.com"}))
    assert p.returncode == 1 and "The answer 'relay_user' is missing" in p.stderr


@pytest.mark.parametrize("key,value", [
    ("master_fqdn", "puppet"),                      # no domain
    ("master_fqdn", "Puppet.Example.com"),          # certnames are lowercase
    ("firewall_whitelist", "example.com"),          # addresses only
    ("hashman_company", "O'Brien Ltd"),             # written into Python between single quotes
    ("hashman_team", "ops@example.com not-an-address"),
    ("admin_user", "Admin"),                        # Hashman's user names are lowercase
    ("admin_pubkey", "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIp8test p8testuser@example"),  # user_base writes ssh-rsa
    ("hashman_website", "www.example.com"),
    ("enable", "hashman_web nginx_base"),           # only hashman_web and puppet_backup are offered
])
def test_an_invalid_answer_is_refused_by_name(tmp_path, key, value):
    p = run("--answers", write_answers(tmp_path, {**ANSWERS, key: value}))
    assert p.returncode == 1 and f"The answer '{key}' is not valid" in p.stderr


def test_unknown_and_repeated_keys_and_bad_lines_are_refused(tmp_path):
    p = run("--answers", write_answers(tmp_path, ANSWERS, ["admin_shell=/bin/zsh"]))
    assert p.returncode == 1 and "unknown key 'admin_shell'" in p.stderr
    p = run("--answers", write_answers(tmp_path, ANSWERS, ["domain=example.org"]))
    assert p.returncode == 1 and "'domain' is given twice" in p.stderr
    p = run("--answers", write_answers(tmp_path, ANSWERS, ["just some words"]))
    assert p.returncode == 1 and "expected key=value" in p.stderr
    p = run("--answers", str(tmp_path / "absent.answers"))
    assert p.returncode == 1 and "Cannot read the answers file" in p.stderr


# --- the relay password ---------------------------------------------------------------------------------------------

def test_the_relay_password_is_never_an_argument(tmp_path):
    p = run("--relay-password", "s3cret")
    assert p.returncode == 1 and "Unknown option: --relay-password" in p.stderr
    p = run("--relay", "s3cret")
    assert p.returncode == 1 and "Unexpected argument 's3cret'" in p.stderr
    # no option of the script takes a password
    options = set(re.findall(r"^\s*(--[a-z-]+)\s*(?:\|[^)]*)?\)", SCRIPT.read_text(), re.M))
    # --set-password (HQ 2026-12-19 (4)) takes a Hashman user name, checked as one; the password is typed on the terminal
    assert options and not any("pass" in o for o in options - {"--set-password"}), options
    p = run("--set-password", "S3cret!")
    assert p.returncode == 1 and "--set-password takes a Hashman user name" in p.stderr


@pytest.mark.parametrize("key", ["relay_password", "relay_pass", "password"])
def test_the_relay_password_is_never_read_from_the_answers_file(tmp_path, key):
    p = run("--answers", write_answers(tmp_path, {**ANSWERS, **RELAY}, [f"{key}=s3cret"]))
    assert p.returncode == 1 and f"'{key}' is refused" in p.stderr and "s3cret" not in p.stdout + p.stderr


def test_the_password_is_read_without_echo_from_the_terminal_only():
    text = SCRIPT.read_text()
    body = text.split("read_relay_password () {")[1].split("\n}\n")[0]
    assert body.count("read -r -s -p") == 2 and body.count("< /dev/tty") == 2


# --- the template ---------------------------------------------------------------------------------------------------

def placeholders(text):
    return set(re.findall(r"@@([A-Z_]+)@@", text))


def test_every_placeholder_is_filled_from_an_answer(tmp_path):
    names = placeholders(TEMPLATE.read_text())
    assert names, "the template has no placeholder"
    for answers in (ANSWERS, {**ANSWERS, **RELAY}):
        p = show(tmp_path, answers)
        assert p.returncode == 0, p.stderr
        assert "@@" not in p.stdout
        for key, value in answers.items():
            if key in ("admin_user", "admin_name", "admin_pubkey"):
                continue  # Hashman's first administrator: pp_auth calls, not Hiera
            for item in re.split(r"[,\s]+", value.strip('"')) if key in (
                    "ntp_servers", "firewall_whitelist", "hashman_team") else [value.strip('"')]:
                assert item in p.stdout, (key, item)
    # the script fills exactly the template's placeholders
    script_names = set(re.findall(r"\[([A-Z_]+)\]=", SCRIPT.read_text())) | set(
        re.findall(r"val\[([A-Z_]+)\]=", SCRIPT.read_text()))
    assert names <= script_names, names - script_names


def test_the_rendered_yaml_parses_and_the_mail_block_follows_the_relay(tmp_path):
    yaml = pytest.importorskip("yaml")
    without = yaml.safe_load(show(tmp_path, ANSWERS).stdout)
    assert without["hashman::testenv"] == "True"
    assert "postfix_smtp_node::relayhost" not in without
    assert without["firewall::whitelist"] == ["127.0.0.1", "192.0.2.10"]
    assert without["hashman::team"] == "[ 'ops@example.com', 'p8testuser@example.com' ]"
    assert without["hashman::sslprefix"] == "puppet.example.com"  # the default
    assert without["hashman::company"] == "Example & Co"
    relay = yaml.safe_load(show(tmp_path, {**ANSWERS, **RELAY}).stdout)
    assert relay["hashman::testenv"] == "False"
    assert relay["postfix_smtp_node::relayhost"] == "smtp.example.com"
    assert relay["postfix_smtp_node::relayport"] == "2525"
    assert relay["postfix_smtp_node::myorigin"] == "mail.example.com"
    assert relay["puppet::postfix_smtp_node::relayuser"] == "p8test-relay"
    assert relay["puppet::postfix_smtp_node::relaypass"] == "<hidden>"  # --show-common-yaml never shows it


def test_the_mail_block_has_its_markers():
    text = TEMPLATE.read_text()
    assert text.count("\n# >>> mail") == 1 and text.count("\n# <<< mail") == 1
    assert text.index("# >>> mail") < text.index("hashman::testenv") < text.index("# <<< mail")


def lookups_without_default(repo):
    """Every key a manifest looks up with no default: lookup('key') and lookup(['<certname>::key', 'key'])."""
    keys = set()
    for pp in sorted((repo / "manifests").glob("*.pp")):
        text = pp.read_text()
        keys |= set(re.findall(r"lookup\s*\(\s*'([^']+)'\s*\)", text))
        keys |= set(re.findall(r"lookup\s*\(\s*\[\s*\"[^\"]*\"\s*,\s*'([^']+)'\s*\]\s*\)", text))
    return keys


@pytest.mark.skipif(not (REPO / "manifests").is_dir(), reason=f"no repository at {REPO} (set P8_REPO)")
def test_every_lookup_without_a_default_is_in_the_template():
    keys = lookups_without_default(REPO)
    assert len(keys) > 20, keys
    text = TEMPLATE.read_text()
    missing = [k for k in sorted(keys) if not re.search(rf"^(@@[A-Z_]+@@)*{re.escape(k)}:", text, re.M)]
    assert not missing, missing


# --- the Puppetfile -------------------------------------------------------------------------------------------------

def mods(path):
    out = {}
    for line in Path(path).read_text().splitlines():
        m = re.match(r"\s*mod\s+'([^']+)'\s*(?:,\s*'([^']*)')?\s*$", line)
        if m:
            assert m.group(1) not in out, f"{m.group(1)} twice in {path}"
            out[m.group(1)] = m.group(2)
        else:
            assert not re.match(r"\s*mod\b", line), f"a mod line this test cannot read: {line}"
    return out


def test_every_module_is_pinned():
    pins = mods(PUPPETFILE)
    assert len(pins) >= 20
    assert all(v and re.fullmatch(r"\d+\.\d+\.\d+", v) for v in pins.values()), pins


@pytest.mark.skipif(not (REPO / ".codex_state/lab/Puppetfile").is_file(), reason=f"no lab Puppetfile under {REPO}")
def test_the_pins_are_the_lab_masters():
    assert mods(PUPPETFILE) == mods(REPO / ".codex_state/lab/Puppetfile")
    forge = [line for line in PUPPETFILE.read_text().splitlines() if line.startswith("forge ")]
    lab_forge = [line for line in (REPO / ".codex_state/lab/Puppetfile").read_text().splitlines()
                 if line.startswith("forge ")]
    assert forge == lab_forge


def test_rehearsal_pass_1_fixes_are_in_place():
    # 2026-12-17, master rehearsal pass 1: apt-daily held for the whole run; every Error: line shown; no `install` from
    # /dev/stdin (rust-coreutils on 26.04 cannot copy it over an existing file); the relay hint names the real path
    text = SCRIPT.read_text()
    assert "systemctl mask --runtime apt-daily.service apt-daily-upgrade.service" in text and "trap unmask_apt EXIT" in text
    assert not re.search(r"\binstall\b[^\n]*/dev/stdin", text)
    assert "grep -E '^Error:'" in text and "head -n 40 <<< \"$errs\"" in text
    assert "util/install-puppet-master.sh --relay" in text and "sudo $0 --relay" not in text


def test_the_ca_names_puppet_and_puppet_domain_once_each():
    # master rehearsal pass 2 (2026-12-17): `ca setup` took only the certname and the FQDN (the certname twice), so a
    # master not named puppet.DOMAIN lacked the name the node installer defaults to
    text = SCRIPT.read_text()
    assert '--subject-alt-names $CA_ALT_NAMES"' in text and '--subject-alt-names $CERTNAME' not in text
    assert 'CA_ALT_NAMES=$(printf \'%s\\n\' "$MASTER_FQDN" puppet "puppet.${ANS[domain]}"' in text
    assert "!seen[$0]++" in text


def test_help_lists_every_answer_key():
    # master rehearsal pass 2: the page points to --help for the optional keys
    out = run("--help").stdout
    for key in ("master_fqdn", "hashman_sslprefix", "relay_host", "relay_port", "relay_origin", "relay_user", "nodes_repo"):
        assert key in out


# --- --enable, --set-password and passwd_common (script changes 3 to 5, HQ 2026-12-19 (4); HQ 2026-12-24 C) ---------

def test_enable_takes_hashman_web_or_puppet_backup_only():
    p = run("--enable")
    assert p.returncode == 1 and "--enable needs a value" in p.stderr
    p = run("--enable", "nginx_base")
    assert p.returncode == 1 and "--enable takes hashman_web or puppet_backup, not 'nginx_base'" in p.stderr


def test_set_password_takes_a_hashman_user_name_and_no_answers_file(tmp_path):
    p = run("--set-password", "Bad.User")
    assert p.returncode == 1 and "--set-password takes a Hashman user name" in p.stderr
    p = run("--set-password", "--answers", write_answers(tmp_path, ANSWERS))
    assert p.returncode == 1 and "take no --answers file" in p.stderr
    p = run("--enable", "puppet_backup", "--answers", write_answers(tmp_path, ANSWERS))
    assert p.returncode == 1 and "take no --answers file" in p.stderr


@pytest.mark.skipif(os.geteuid() == 0, reason="the root check needs a non-root caller")
def test_enable_and_set_password_need_root_and_change_nothing_before_that_check():
    for args in (("--enable", "puppet_backup"), ("--set-password",), ("--set-password", "p8testuser")):
        p = run(*args)
        assert p.returncode == 1 and "Run this as root" in p.stderr, args
    assert log_untouched()


def test_help_lists_the_new_modes_and_the_enable_key():
    p = run("--help")
    assert "--enable hashman_web|puppet_backup" in p.stdout and "--set-password [USER]" in p.stdout
    assert re.search(r"^  enable +no +classes to turn on", p.stdout, re.M)


def test_the_admin_goes_into_passwd_common_only_once_their_password_is_set():
    # user_base treats an entry with '!' (the expired temporary password included) as locked and replaces the SSH key:
    # the class is written only for a set password, only over the installer's own empty class
    text = SCRIPT.read_text()
    body = text.split("admin_into_passwd_common () {", 1)[1].split("\n}\n", 1)[0]
    assert '[ "$(grep -v \'^#\' "$f")" = "class passwd_common {}" ] || return 1' in body
    assert "[[ \"$entry\" != *'!'* ]] || return 1" in body
    assert "infra_populi::users_sudoers { 'admins':" in body and "myhash => $::P8ADMIN_pwd_hash" in body
    # called after a password change and at the end of the install's Hashman step, each followed by an agent run
    assert text.count("if admin_into_passwd_common; then agent_run; fi") == 2
    setpw = text.split('if [ "$MODE" = "setpw" ]; then', 1)[1].split("\nfi\n", 1)[0]
    assert setpw.index("setpwint") < setpw.index("still expired or locked") < setpw.index("admin_into_passwd_common")


def test_enable_turns_on_only_the_installers_commented_line_and_hashman_web_needs_its_certificate():
    text = SCRIPT.read_text()
    body = text.split("enable_class () {", 1)[1].split("\n}\n", 1)[0]
    assert 'for f in "$prefix.key" "$prefix.crt" "$prefix.intermediate.crt"; do' in body
    assert 'grep -qF "$NODE_MARKER" "$NODEFILE"' in body and "s/^  # include infra_populi::${cls}\\$/  include infra_populi::${cls}/" in body
    # the node statement the installer writes carries both commented lines
    assert "  # include infra_populi::hashman_web\n" in text and "  # include infra_populi::puppet_backup\n" in text
