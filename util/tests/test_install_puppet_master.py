"""util/install-puppet-master.sh, its common.yaml template and the repository-root Puppetfile: static tests only.
No root, no network, nothing on the machine changes (every path tested here stops before the root check or renders
to stdout). Installs are tested on real machines, not here."""
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]  # the repository (util/tests -> repo)
SCRIPT = ROOT / "util" / "install-puppet-master.sh"
TEMPLATE = ROOT / "util" / "master" / "common.yaml.template"
PUPPETFILE = ROOT / "Puppetfile"
REPO = ROOT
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
    # --set-password takes a Hashman user name, checked as one; the password is typed on the terminal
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


@pytest.mark.skipif(not (REPO / "manifests").is_dir(), reason=f"no manifests/ under {REPO}")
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
    for key in ("master_fqdn", "hashman_sslprefix", "relay_host", "relay_port", "relay_origin", "relay_user", "nodes_repo",
                "nodes_ref"):
        assert key in out


# --- --enable, --set-password and passwd_common ---------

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
    assert setpw.index('hashman_setpwint "$PW_USER" || exit 1') < setpw.index("admin_into_passwd_common")
    body = function_body("hashman_setpwint")
    assert body.index("setpwint") < body.index("still expired or locked")


def test_enable_turns_on_only_the_installers_commented_line_and_hashman_web_needs_its_certificate():
    text = SCRIPT.read_text()
    body = text.split("enable_class () {", 1)[1].split("\n}\n", 1)[0]
    assert 'for f in "$prefix.key" "$prefix.crt" "$prefix.intermediate.crt"; do' in body
    assert 'grep -qF "$NODE_MARKER" "$NODEFILE"' in body and "s/^  # include infra_populi::${cls}\\$/  include infra_populi::${cls}/" in body
    # the node statement the installer writes carries both commented lines
    assert "  # include infra_populi::hashman_web\n" in text and "  # include infra_populi::puppet_backup\n" in text


# --- the release, git's prompts right after the answers, a stale Hashman lock ---

def function_body(name):
    """The text of one shell function of the script, for running it alone with stubs."""
    text = SCRIPT.read_text()
    m = (re.search(rf"^{re.escape(name)} \(\) \{{\n.*?^\}}\n", text, re.S | re.M)
         or re.search(rf"^{re.escape(name)} \(\) \{{ .*\}}\n", text, re.M))  # a one-line function
    assert m, name
    return m.group(0)


def run_functions(tmp_path, names, body, env=None, path_stubs=None):
    """Runs BODY in bash after the named functions and stub output helpers; PATH_STUBS {name: script} go first on
    PATH."""
    bindir = tmp_path / "bin"
    bindir.mkdir(exist_ok=True)
    for name, script in (path_stubs or {}).items():
        (bindir / name).write_text("#!/bin/bash\n" + script)
        (bindir / name).chmod(0o755)
    prelude = ("print_status () { echo \"STATUS $1\"; }\nprint_warning () { echo \"WARNING $1\"; }\n"
               "print_error () { echo \"ERROR $1\" >&2; }\n")
    script = prelude + "".join(function_body(n) for n in names) + body
    e = {**os.environ, "PATH": f"{bindir}:{os.environ['PATH']}", **(env or {})}
    return subprocess.run(["bash", "-c", script], capture_output=True, text=True, env=e, timeout=30)


FAKE_GIT = """echo "git $*" >> "$GITLOG"
if [ "$1" = ls-remote ]; then
  case " $* " in
    *" --heads "*) printf '%s' "$HEADS" ;;
    *" --exit-code "*) [ -n "$EXISTS" ] && { echo "x refs/heads/$EXISTS"; exit 0; }; exit 2 ;;
  esac
  exit 0
fi
"""


def release_check(tmp_path, ref="", release="", heads="", exists="", checkout=False):
    moddir = tmp_path / "moddir"
    if checkout:
        (moddir / ".git").mkdir(parents=True)
    body = (f"MODDIR={moddir}; REPO_URL=https://git.example.com/infra_populi.git; REF='{ref}'\n"
            f"declare -A ANS=([release]='{release}')\ncheck_release; echo \"OK REF=$REF\"\n")
    return run_functions(tmp_path, ["release_branches", "check_release"], body,
                         env={"GITLOG": str(tmp_path / "git.log"), "HEADS": heads, "EXISTS": exists},
                         path_stubs={"git": FAKE_GIT})


def test_the_first_install_without_a_release_says_that_no_release_branch_exists(tmp_path):
    p = release_check(tmp_path)
    assert p.returncode == 1
    assert "The answer 'release' is missing" in p.stderr and "has no release-* branch yet" in p.stderr


def test_the_first_install_without_a_release_lists_the_release_branches_and_guesses_none(tmp_path):
    heads = "a1 refs/heads/release-1.10.0\na2 refs/heads/release-1.2.0\n"
    p = release_check(tmp_path, heads=heads)
    assert p.returncode == 1
    assert "The releases of https://git.example.com/infra_populi.git: release-1.2.0 release-1.10.0" in p.stderr


def test_the_release_answer_is_deployed_and_must_exist(tmp_path):
    p = release_check(tmp_path, release="release-1.2.0", exists="release-1.2.0")
    assert p.returncode == 0 and "OK REF=release-1.2.0" in p.stdout
    p = release_check(tmp_path, release="release-9.9.9", heads="a1 refs/heads/release-1.2.0\n")
    assert p.returncode == 1 and "has no branch or tag 'release-9.9.9'. Its releases: release-1.2.0" in p.stderr


def test_ref_wins_over_the_release_answer(tmp_path):
    p = release_check(tmp_path, ref="main", release="release-1.2.0", exists="main")
    assert p.returncode == 0 and "OK REF=main" in p.stdout


def test_a_rerun_without_ref_leaves_the_checkout_and_asks_nothing(tmp_path):
    p = release_check(tmp_path, checkout=True)
    assert p.returncode == 0 and "OK REF=" in p.stdout
    assert not (tmp_path / "git.log").exists()


def test_no_default_guess_is_left_in_the_deploy_step():
    text = SCRIPT.read_text()
    assert "REF=main" not in text and "no release tag yet" not in text


def stage(tmp_path, repo, tty, ref=""):
    body = (f"NODESDIR={tmp_path}/nodes; NODES_STAGE={tmp_path}/stage; TTY_DEV=/dev/null\n"
            f"have_tty () {{ return {0 if tty else 1}; }}\n"
            f"declare -A ANS=([nodes_repo]='{repo}' [nodes_ref]='{ref}')\nstage_nodes_repo; echo \"RC $?\"\n")
    git = 'echo "git $* GIT_TERMINAL_PROMPT=${GIT_TERMINAL_PROMPT-unset}" >> "$GITLOG"; mkdir -p "${@: -1}/.git"\n'
    return run_functions(tmp_path, ["stage_nodes_repo"], body, env={"GITLOG": str(tmp_path / "git.log")},
                         path_stubs={"git": git})


def test_an_https_nodes_repository_is_cloned_on_the_terminal_with_no_credential_helper(tmp_path):
    p = stage(tmp_path, "https://git.example.com/ops/puppet-nodes.git", tty=True)
    assert p.returncode == 0, p.stderr
    assert "give the user and token of git.example.com: nothing stores them" in p.stdout
    calls = (tmp_path / "git.log").read_text()
    assert f"git -c credential.helper= clone --quiet https://git.example.com/ops/puppet-nodes.git {tmp_path}/stage" in calls
    assert (tmp_path / "stage" / ".git").is_dir()


def test_without_a_terminal_git_never_prompts(tmp_path):
    p = stage(tmp_path, "https://git.example.com/ops/puppet-nodes.git", tty=False)
    assert "GIT_TERMINAL_PROMPT=0" in (tmp_path / "git.log").read_text()


def test_an_ssh_nodes_repository_is_not_staged(tmp_path):
    p = stage(tmp_path, "git@git.example.com:ops/puppet-nodes.git", tty=True)
    assert p.returncode == 0 and not (tmp_path / "git.log").exists()


@pytest.mark.parametrize("url", ["https://user:token@git.example.com/ops/puppet-nodes.git",
                                 "https://user@git.example.com/ops/puppet-nodes.git"])
def test_a_nodes_repository_url_with_credentials_is_refused(tmp_path, url):
    p = run("--answers", write_answers(tmp_path, {**ANSWERS, "nodes_repo": url}))
    assert p.returncode == 1 and "The answer 'nodes_repo' is not valid" in p.stderr
    assert "Run this as root" not in p.stderr


def test_every_question_comes_before_the_long_steps():
    text = SCRIPT.read_text()
    main = text.split("# 5) CHECKS", 1)[1]
    asks = [main.index(x) for x in ("ask_everything", "read_relay_password", "check_release", "stage_nodes_repo")]
    assert asks == sorted(asks)
    assert asks[-1] < main.index("Installing openvox-server") and asks[-1] < main.index("apt-get")
    assert "elif [ -d \"$NODES_STAGE/.git\" ]; then" in main  # the staged clone moves into manifests/nodes


def stale_lock(tmp_path, running):
    lock = tmp_path / "pp_auth.lock"
    (lock / "db").mkdir(parents=True)
    body = f"HASHMAN_LOCK={lock}\nclear_stale_hashman_lock; echo \"RC $?\"\n"
    pgrep = f"exit {0 if running else 1}\n"
    return lock, run_functions(tmp_path, ["clear_stale_hashman_lock"], body, path_stubs={"pgrep": pgrep})


def test_a_stale_hashman_lock_is_moved_aside_under_a_dated_name_never_deleted(tmp_path):
    lock, p = stale_lock(tmp_path, running=False)
    assert not lock.exists()
    (aside,) = tmp_path.glob("pp_auth.lock.stale-*")
    assert re.fullmatch(r"pp_auth\.lock\.stale-\d{8}T\d{6}Z", aside.name) and (aside / "db").is_dir()
    lines = [l for l in p.stdout.splitlines() if l.startswith("WARNING")]
    assert lines == [f"WARNING Hashman's lock {lock} was left by a Hashman command that stopped (none is running): "
                     f"moved aside to {aside}."]


def test_a_lock_held_by_a_running_hashman_command_is_left_alone(tmp_path):
    lock, p = stale_lock(tmp_path, running=True)
    assert lock.is_dir() and not list(tmp_path.glob("pp_auth.lock.stale-*")) and "WARNING" not in p.stdout


def setpw(tmp_path, entry, lock_held):
    lock = tmp_path / "pp_auth.lock"
    hashes = tmp_path / "hashes.pp"
    hashes.write_text(f"$p8testuser_pwd_hash = {entry}\n")
    pp = tmp_path / "pp_auth.sh"
    pp.write_text("#!/bin/bash\necho \"pp_auth $*\" >> \"$PPLOG\"\nexit 1\n")
    pp.chmod(0o755)
    if lock_held:
        lock.mkdir()
    body = (f"HASHMAN_LOCK={lock}; HASHES={hashes}; PPAUTH={pp}; TTY_DEV=/dev/null\n"
            "hashman_setpwint p8testuser < /dev/null; echo \"RC $?\"\n")
    return run_functions(tmp_path, ["clear_stale_hashman_lock", "hashman_setpwint", "hash_entry_of"], body,
                         env={"PPLOG": str(tmp_path / "pp.log")}, path_stubs={"pgrep": "exit 0\n"})


def test_set_password_names_the_lock_when_a_held_lock_is_the_cause(tmp_path):
    p = setpw(tmp_path, "'$!$6$x'", lock_held=True)
    assert "RC 1" in p.stdout and "Hashman's lock" in p.stderr and "is held by a running Hashman command" in p.stderr
    assert "still expired or locked" not in p.stderr
    assert (tmp_path / "pp.log").read_text().count("setpwint p8testuser") == 3


def test_set_password_names_the_entry_when_no_lock_is_held(tmp_path):
    p = setpw(tmp_path, "'$!$6$x'", lock_held=False)
    assert "RC 1" in p.stdout and "still expired or locked" in p.stderr and "Hashman's lock" not in p.stderr


def test_both_password_paths_go_through_the_lock_check():
    text = SCRIPT.read_text()
    assert text.count('"$PPAUTH" setpwint') == 1  # only inside hashman_setpwint
    assert 'hashman_setpwint "$PW_USER" || exit 1' in text and 'hashman_setpwint "$ADMIN"' in text


# --- nodes_ref ---------------------------------------------------------------------------

def test_an_https_nodes_repository_is_staged_at_the_named_branch(tmp_path):
    p = stage(tmp_path, "https://git.example.com/ops/puppet-nodes.git", tty=True, ref="p8-conversion")
    assert p.returncode == 0, p.stderr
    calls = (tmp_path / "git.log").read_text()
    assert (f"git -c credential.helper= clone --quiet --branch p8-conversion https://git.example.com/ops/puppet-nodes.git "
            f"{tmp_path}/stage") in calls


def nodes_repo_with_two_branches(tmp_path):
    """A local repository whose default branch (main) and branch p8-conversion each hold a file of their own."""
    src = tmp_path / "src"
    env = {**os.environ, "GIT_AUTHOR_NAME": "p8test", "GIT_AUTHOR_EMAIL": "p8test@example.invalid",
           "GIT_COMMITTER_NAME": "p8test", "GIT_COMMITTER_EMAIL": "p8test@example.invalid"}
    for cmd in (["git", "init", "-q", "-b", "main", str(src)],
                ["sh", "-c", f"echo 'node default {{}}' > {src}/main.pp"],
                ["git", "-C", str(src), "add", "."], ["git", "-C", str(src), "commit", "-q", "-m", "main"],
                ["git", "-C", str(src), "checkout", "-q", "-b", "p8-conversion"],
                ["sh", "-c", f"echo 'node default {{}}' > {src}/converted.pp"],
                ["git", "-C", str(src), "add", "."], ["git", "-C", str(src), "commit", "-q", "-m", "converted"],
                ["git", "-C", str(src), "checkout", "-q", "main"]):
        subprocess.run(cmd, check=True, env=env, capture_output=True)
    return src


def clone_layout(tmp_path, ref):
    src = nodes_repo_with_two_branches(tmp_path)
    body = (f"NODES_REPO={src}; NODESDIR={tmp_path}/nodes; LOG={tmp_path}/log; DEPLOY_USER=deployment\n"
            f"DEPLOY_HOME={tmp_path}/home; MASTER_FQDN=puppet.example.com\n"
            f"declare -A ANS=([nodes_repo]='{src}' [nodes_ref]='{ref}')\nclone_nodes_repo; echo \"RC $?\"\n")
    runuser = 'while [ "$1" != "--" ]; do shift; done; shift; exec "$@"\n'  # runs the command as the caller
    return run_functions(tmp_path, ["clone_nodes_repo"], body, path_stubs={"runuser": runuser})


def test_the_layout_clones_the_named_branch_of_the_nodes_repository(tmp_path):
    p = clone_layout(tmp_path, "p8-conversion")
    assert p.returncode == 0 and "RC 0" in p.stdout, p.stderr
    nodes = tmp_path / "nodes"
    head = subprocess.run(["git", "-C", str(nodes), "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True)
    assert head.stdout.strip() == "p8-conversion" and (nodes / "converted.pp").is_file()


def test_without_nodes_ref_the_layout_clones_the_default_branch(tmp_path):
    p = clone_layout(tmp_path, "")
    assert p.returncode == 0 and "RC 0" in p.stdout, p.stderr
    nodes = tmp_path / "nodes"
    head = subprocess.run(["git", "-C", str(nodes), "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True)
    assert head.stdout.strip() == "main" and not (nodes / "converted.pp").exists()


@pytest.mark.parametrize("ref", ["--upload-pack=x", "a b", "-x"])
def test_a_nodes_ref_that_is_not_a_ref_name_is_refused(tmp_path, ref):
    p = run("--answers", write_answers(tmp_path, {**ANSWERS, "nodes_repo": "git@git.example.com:ops/nodes.git",
                                                 "nodes_ref": ref}))
    assert p.returncode == 1 and "The answer 'nodes_ref' is not valid" in p.stderr


# --- the Done line names the release ------------------------------------------------------

def deployed(tmp_path, detach=False):
    moddir = tmp_path / "moddir"
    env = {**os.environ, "GIT_AUTHOR_NAME": "p8test", "GIT_AUTHOR_EMAIL": "p8test@example.invalid",
           "GIT_COMMITTER_NAME": "p8test", "GIT_COMMITTER_EMAIL": "p8test@example.invalid"}
    cmds = [["git", "init", "-q", "-b", "main", str(moddir)],
            ["sh", "-c", f"printf '{{\\n  \"name\": \"infra_populi\",\\n  \"version\": \"1.0.0\",\\n}}\\n' > {moddir}/metadata.json"],
            ["git", "-C", str(moddir), "add", "."], ["git", "-C", str(moddir), "commit", "-q", "-m", "one"],
            ["git", "-C", str(moddir), "tag", "p8test-tag"],
            ["git", "-C", str(moddir), "commit", "-q", "--allow-empty", "-m", "two"],
            ["git", "-C", str(moddir), "checkout", "-q", "-b", "release-1.0.0"]]
    if detach:
        cmds.append(["git", "-C", str(moddir), "checkout", "-q", "--detach"])
    for cmd in cmds:
        subprocess.run(cmd, check=True, env=env, capture_output=True)
    return run_functions(tmp_path, ["deployed_name"], f"MODDIR={moddir}\ndeployed_name\n")


def test_the_done_line_names_the_release_branch_and_its_version(tmp_path):
    p = deployed(tmp_path)
    assert p.returncode == 0, p.stderr
    assert re.fullmatch(r"release-1\.0\.0 \(version 1\.0\.0, p8test-tag-1-g[0-9a-f]+\)\n", p.stdout), p.stdout
    assert 'Done: $MASTER_FQDN is an OpenVox 8 master with infra_populi $(deployed_name).' in SCRIPT.read_text()


def test_a_checkout_on_no_branch_is_named_by_its_description_and_version(tmp_path):
    p = deployed(tmp_path, detach=True)
    assert p.returncode == 0, p.stderr
    assert re.fullmatch(r"p8test-tag-1-g[0-9a-f]+ \(version 1\.0\.0\)\n", p.stdout), p.stdout
