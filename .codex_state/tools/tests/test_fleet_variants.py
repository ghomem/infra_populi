"""fleet_variants.py (HQ 2026-11-23 ruling 1c): parameter names and counts from the fleet, never a value."""

import importlib
import sys

import pytest

from conftest import TOOLS

sys.path.insert(0, str(TOOLS))

SECRET = "p8test-value-never-recorded"


@pytest.fixture
def fleet(tmp_path, monkeypatch):
    nodes, company = tmp_path / "nodes", tmp_path / "company"
    for d in ("services", "operations", "desktops", "deleted", "tests", "passwd"):
        (nodes / d).mkdir(parents=True)
    (company / "manifests").mkdir(parents=True)
    (nodes / "common.pp").write_text(f"$x = '{SECRET}'\n")
    (nodes / "services" / "a.pp").write_text(
        "node 'a' {\n"
        "  # class { 'infra_populi::firewall_secure': strict => true }  (a comment)\n"
        f"  class {{ 'infra_populi::firewall_secure': strict => true, extra => {{ k => '{SECRET}' }}, }}\n"
        "  include meaningful_puppet::web\n"
        "}\n")
    (nodes / "operations" / "b.pp").write_text(
        f"node 'b' {{\n  class {{ '::infra_populi::firewall_secure': strict => false, ports => ['{SECRET}'] }}\n}}\n")
    (nodes / "desktops" / "d.pp").write_text("node /^lap/ {\n  include meaningful_puppet::web\n}\n")
    (nodes / "deleted" / "old.pp").write_text("node 'old' { class { 'infra_populi::firewall_secure': strict => true } }\n")
    (nodes / "tests" / "t.pp").write_text("node 't' { class { 'infra_populi::firewall_secure': strict => true } }\n")
    (nodes / "passwd" / "p.pp").write_text(
        "class passwd_x { infra_populi::user_base { 'u': shell => '/bin/zsh' } }\n")
    (company / "manifests" / "web.pp").write_text(
        f"class meaningful_puppet::web {{\n  infra_populi::nginx_frontend {{ 'w': domain => '{SECRET}' }}\n}}\n")
    monkeypatch.setenv("P8_FLEET_DIR", str(nodes))
    monkeypatch.setenv("P8_COMPANY_DIR", str(company))
    import fleet_variants
    return importlib.reload(fleet_variants)


def test_counts_production_statements_directly_and_through_a_company_class(fleet):
    assert fleet.count("firewall_secure", "strict") == "2"  # a and b; deleted/ and tests/ do not count
    assert fleet.count("firewall_secure", "extra") == "1"
    assert fleet.count("firewall_secure", "ignore_patterns") == "0"
    assert fleet.count("nginx_frontend", "domain") == "2"  # a and the desktops statement, through meaningful_puppet::web


def test_nested_hash_keys_are_not_parameters(fleet):
    assert fleet.count("firewall_secure", "k") == "0"


def test_the_passwd_layer_is_never_read_and_its_classes_are_undeterminable(fleet):
    assert fleet.count("user_base", "shell") == "undeterminable"
    assert "user_base" not in fleet.usage()


def test_the_table_records_names_and_counts_never_a_value(fleet):
    text = fleet.render()
    assert "| firewall_secure | strict | 2 |" in text
    assert SECRET not in text and "true" not in text.split("| class |")[1]


def test_a_composite_forwards_the_parameter_to_its_component(fleet, monkeypatch, tmp_path):
    repo = tmp_path / "repo"
    (repo / "manifests").mkdir(parents=True)
    (repo / "manifests" / "node_base.pp").write_text(
        "class infra_populi::node_base ($fw_strict = false) {\n"
        "  class { 'infra_populi::firewall_secure': strict => $fw_strict }\n}\n")
    (fleet.fleet_dir() / "services" / "c.pp").write_text(
        "node 'c' { class { 'infra_populi::node_base': fw_strict => true } }\n")
    monkeypatch.setattr(fleet, "REPO", repo)
    assert fleet.count("firewall_secure", "strict") == "3"
    assert fleet.count("node_base", "fw_strict") == "1"


@pytest.fixture
def le_fleet(tmp_path, monkeypatch):
    nodes, company = tmp_path / "nodes", tmp_path / "company"
    for d in ("services", "operations", "deleted", "passwd"):
        (nodes / d).mkdir(parents=True)
    (company / "manifests").mkdir(parents=True)
    (nodes / "services" / "a.pp").write_text(
        "node 'a' {\n  class { 'infra_populi::letsencrypt_base': provider => 'hetzner', dns_api_token => "
        f"'{SECRET}', extra => {{ provider => 'digitalocean' }} }}\n}}\n")
    (nodes / "services" / "b.pp").write_text(
        f"node 'b' {{\n  class {{ 'infra_populi::letsencrypt_base': provider => '{SECRET}-provider' }}\n}}\n")
    (nodes / "operations" / "c.pp").write_text(
        "node 'c' {\n  include meaningful_puppet::le\n}\n")
    (nodes / "operations" / "d.pp").write_text(
        "node 'd' {\n  class { 'infra_populi::letsencrypt_base': domains => ['x'] }\n}\n")
    (nodes / "deleted" / "old.pp").write_text(
        "node 'old' { class { 'infra_populi::letsencrypt_base': provider => 'hetzner' } }\n")
    (company / "manifests" / "le.pp").write_text(
        "class meaningful_puppet::le {\n  class { 'infra_populi::letsencrypt_base': provider => $p }\n}\n")
    monkeypatch.setenv("P8_FLEET_DIR", str(nodes))
    monkeypatch.setenv("P8_COMPANY_DIR", str(company))
    import fleet_variants
    return importlib.reload(fleet_variants)


def test_variant_counts_the_classes_own_enum_values_and_names_no_other(le_fleet, capsys):
    # HQ 2026-12-01 item 4: a value and a count only; the Enum comes from the repository's manifest
    assert le_fleet.enum_values("letsencrypt_base", "provider") == ["digitalocean", "hetzner", "hetzner-cloud"]
    assert le_fleet.variant_usage("letsencrypt_base", "provider") == {
        "digitalocean": 0, "hetzner": 1, "hetzner-cloud": 0, "other": 1, "not a literal": 1}
    assert le_fleet.main(["variant", "letsencrypt_base", "provider"]) == 0
    out = capsys.readouterr().out
    assert "  hetzner: 1\n" in out and "  other: 1\n" in out and SECRET not in out


def test_variant_refuses_a_parameter_that_is_not_an_enum(le_fleet, capsys):
    assert le_fleet.main(["variant", "letsencrypt_base", "dns_api_token"]) == 2
    assert SECRET not in capsys.readouterr().out


def test_variant_of_a_passwd_layer_class_is_undeterminable(le_fleet, capsys):
    assert le_fleet.variant_usage("letsencrypt_certificate", "provider") is None


def test_top_level_value_reads_only_the_named_parameter():
    sys.path.insert(0, str(TOOLS))
    import fleet_variants
    body = f" provider => 'hetzner-cloud', note => '{SECRET}', h => {{ provider => 'hetzner' }} "
    assert fleet_variants.top_level_value(body, "provider", ["hetzner", "hetzner-cloud"]) == "hetzner-cloud"
    assert fleet_variants.top_level_value(body, "note", ["hetzner"]) == "other"
    assert fleet_variants.top_level_value(" x => 1 ", "provider", ["hetzner"]) is None


# HQ 2026-12-03 (2) ruling 3: how many production statements run a class on a parameter's default (declare it, directly,
# through a company class or a composite, while nothing passes the parameter): counts and repository names only.
def test_on_default_counts_statements_that_declare_the_class_and_pass_nothing(fleet, monkeypatch, tmp_path):
    repo = tmp_path / "repo"
    (repo / "manifests").mkdir(parents=True)
    (repo / "manifests" / "node_base.pp").write_text(
        "class infra_populi::node_base ($fw_strict = false) {\n"
        "  class { 'infra_populi::firewall_secure': strict => $fw_strict }\n  include infra_populi::dns_client\n}\n")
    (fleet.fleet_dir() / "services" / "c.pp").write_text("node 'c' { include infra_populi::node_base }\n")
    (fleet.fleet_dir() / "services" / "e.pp").write_text(
        "node 'e' { class { 'infra_populi::dns_client': nameservers => ['x'] } }\n")
    monkeypatch.setattr(fleet, "REPO", repo)
    # firewall_secure: a and b set strict; c reaches it through node_base, which passes strict
    assert fleet.on_default("firewall_secure", "strict") == {
        "declared": 3, "set_by_the_statement": 2, "passed_by_a_composite": 1, "composites": ["node_base"],
        "on_the_default": 0}
    got = fleet.on_default("firewall_secure", "ports")  # b sets ports; a and c run on its default
    assert (got["declared"], got["set_by_the_statement"], got["on_the_default"]) == (3, 1, 2)
    got = fleet.on_default("dns_client", "nameservers")  # c through node_base (passes nothing), e sets it
    assert (got["declared"], got["set_by_the_statement"], got["on_the_default"]) == (2, 1, 1)
    assert fleet.on_default("user_base", "shell") is None
    assert SECRET not in repr(fleet.on_default("nginx_frontend", "domain"))
