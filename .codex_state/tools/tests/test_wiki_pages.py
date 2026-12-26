"""wiki_pages.py: the generated wiki pages, from a small repository built in tmp_path (no network, nothing else read).
In the repository it lives at .codex_state/tools/wiki_pages.py with this file in .codex_state/tools/tests/."""
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TOOL = next(p for p in (HERE / "wiki_pages.py", HERE.parent / "wiki_pages.py") if p.exists())
sys.path.insert(0, str(TOOL.parent))
import wiki_pages as wp  # noqa: E402

MANIFEST_A = """\
# Puppet 8 migration: release-0.9.10 manifest validated unchanged.
### Purpose ########
# This class does alpha things
class infra_populi::alpha (
  $x = 1,
) {
  # lookup('commented::out') is not a lookup
  $mysystype = 'puppet'
  $hostname  = $facts['networking']['hostname']
  $localdir  = lookup('filesystem::localdir')
  $basedir   = lookup("${mysystype}::basedir")
  $origin    = lookup( [ "${clientcert}::alpha::origin",  'alpha::origin'  ] )
  $nets      = lookup({ name => "${clientcert}::alpha::nets", default_value => '127.0.0.0/8' })
  $dest      = lookup( { name => [ "${clientcert}::alpha::dest",  'alpha::dest'  ] ,
                         default_value => $hostname })
  $groups    = join([lookup ( "${clientcert}::ssh::othergroups", String, 'first', '' ), ' ssh_in'])
  $compress  = lookup( { 'name' => "${mysystype}::compression", 'default_value' => true } )
  $msg       = "it's # not a comment"
}
"""
MANIFEST_B = """\
### Purpose ########
# This defined type is a helper
define infra_populi::beta ( $y = '' ) {
  $bindir = lookup('filesystem::localdir')
}
"""
MANIFEST_C = "### Purpose ########\n# RHEL only\nclass infra_populi::gamma {}\n"
MANIFEST_D = "### Purpose ########\n# Checked by hand\ndefine infra_populi::delta {}\n"

APPROVAL = """\
# Behaviour approval report (generated)

## Summary

- Done classes: 4. Owner-validated: delta. Retired: oldclass. Blocked: none.

## For Salatiel's decision

### Behaviour findings

- **alpha** — the-rhel-check (variant rhel) (escalations/alpha.behaviour.md) — *accepted as known (x)*

### Open rows by what would lift them

## One row per class

| class | prod | node | behaviour | 26.04 | proven | open | stand-in | finding | local changes |
|---|---:|---|---|---|---:|---:|---|---|---|
| alpha | 3 | ubuntu + ubuntu2 | finding | pass | 5 | 0 |  | yes |  |
| beta | 1 | ubuntu | deferred | deferred | 0 | 0 | yes |  |  |
| gamma | RedHat-only | rhel9 | pass | not-run | 3 | 0 |  |  |  |

## Per class
"""

NODES = """\
default: ubuntu
nodes:
  ubuntu: {os_family: Debian, os_release: '24.04'}
  ubuntu2: {os_family: Debian, os_release: '24.04'}
  rhel9: {os_family: RedHat, os_release: '9'}
platforms: {}
"""

TEMPLATE = """\
filesystem::localdir: '/opt/infra-populi'
puppet::basedir: '/etc/puppetlabs/'
# puppet::compression: true
ntp::servers: @@NTP_SERVERS@@
@@MAIL_ON@@@@CERTNAME@@::alpha::nets: '10.0.0.0/8'
"""


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "manifests").mkdir()
    for name, text in (("alpha", MANIFEST_A), ("beta", MANIFEST_B), ("gamma", MANIFEST_C), ("delta", MANIFEST_D)):
        (tmp_path / "manifests" / f"{name}.pp").write_text(text)
    checks = tmp_path / "spec/behaviour/checks"
    checks.mkdir(parents=True)
    (checks / "alpha.yml").write_text(textwrap.dedent("""\
        class: alpha
        purpose: 'A short label: the longer clause after it (with a note); and more.'
        variants:
        - name: rhel
          node: rhel9
        """))
    (checks / "gamma.yml").write_text("class: gamma\npurpose: Makes RHEL things work. Details.\napply:\n  node: rhel9\n")
    (tmp_path / ".codex_state/lab").mkdir(parents=True)
    (tmp_path / ".codex_state/lab/nodes.yml").write_text(NODES)
    (tmp_path / ".codex_state/approval_report.md").write_text(APPROVAL)
    (tmp_path / "util/master").mkdir(parents=True)
    (tmp_path / "util/master/common.yaml.template").write_text(TEMPLATE)
    return tmp_path


def lookups(repo, name="alpha"):
    return {tuple(lk["names"]): lk["default"] for lk in wp.manifest_lookups(repo / "manifests" / f"{name}.pp")}


def test_every_lookup_form_is_read_with_its_names_and_default(repo):
    got = lookups(repo)
    assert got[("filesystem::localdir",)] is wp.MISSING
    assert got[("puppet::basedir",)] is wp.MISSING  # ${mysystype} resolved from its assignment
    assert got[("<certname>::alpha::origin", "alpha::origin")] is wp.MISSING
    assert got[("<certname>::alpha::nets",)] == "127.0.0.0/8"
    assert got[("<certname>::alpha::dest", "alpha::dest")] == "$facts['networking']['hostname']"
    assert got[("<certname>::ssh::othergroups",)] == ""  # positional default, `lookup (` with a space
    assert got[("puppet::compression",)] is True
    assert ("commented::out",) not in got and len(got) == 7


def test_the_line_of_each_lookup_is_kept(repo):
    lines = {tuple(lk["names"]): lk["line"] for lk in wp.manifest_lookups(repo / "manifests/alpha.pp")}
    assert lines[("filesystem::localdir",)] == 10


def test_an_unresolvable_variable_in_a_key_is_shown_as_such():
    assert wp.resolve("${role}::x", {}) == "<$role>::x"
    assert wp.resolve("${clientcert}::x", {}) == "<certname>::x"
    assert wp.resolve("${t}::x", {"t": "'sysmon'"}) == "sysmon::x"


def test_the_hiera_page_lists_each_key_once_with_its_readers_default_and_the_installer(repo):
    page = wp.hiera_reference(repo)
    assert page.startswith("# Hiera reference\n\n<!-- Generated by `python3 .codex_state/tools/wiki_pages.py hiera`")
    # HQ 2026-12-26 item 3: when to use the page, and the one-branch keys in the legend
    assert "Use this page when a node fails to compile on a missing key" in page
    assert "Some required keys are read on one branch only" in page
    assert "| `filesystem::localdir` | **required** | alpha, beta |  | written |" in page
    assert "| `alpha::dest` | `$facts['networking']['hostname']` | alpha | `<certname>::alpha::dest` |  |" in page
    assert "| `<certname>::alpha::nets` | `'127.0.0.0/8'` | alpha | only this form | written |" in page
    assert "| `puppet::compression` | `true` | alpha |  | commented |" in page
    assert "- `ntp::servers` (written)" in page  # a Forge module's key the installer writes
    assert page.count("| `filesystem::localdir` |") == 1


def test_the_class_table_columns_follow_the_runs_and_the_findings(repo):
    page = wp.class_table(repo)
    assert "<!-- Generated by `python3 .codex_state/tools/wiki_pages.py classes`" in page
    # alpha: its finding is on the rhel variant, so Ubuntu stays verified and RHEL 9 carries it
    assert ("| alpha | class | A short label: the longer clause after it | verified | verified, with a known finding |"
            " verified |") in page
    assert "| beta | define | This defined type is a helper | not yet (needs an outside service) | — |" in page
    assert "| gamma | class | Makes RHEL things work | — | verified | — |" in page
    assert "| delta | define | Checked by hand | validated by hand | — | — |" in page
    assert "- **alpha** (RHEL 9): `the-rhel-check`" in page
    assert "**oldclass**: removed from the module" in page


def test_no_production_count_reaches_the_page(repo):
    page = wp.class_table(repo)
    assert "RedHat-only" not in page and "| 3 |" not in page


def test_a_long_purpose_is_cut_at_a_word_boundary():
    out = wp.first_clause("word " * 60, limit=40)
    assert out.endswith(" …") and len(out) <= 42


def test_the_command_prints_both_pages(repo):
    for page, head in (("classes", "# Classes"), ("hiera", "# Hiera reference")):
        p = subprocess.run([sys.executable, str(TOOL), page, "--repo", str(repo)], capture_output=True, text=True)
        assert p.returncode == 0 and p.stdout.startswith(head), p.stderr
