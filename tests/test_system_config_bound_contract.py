"""Pin the documented bound contract without a sibling checkout dependency.

The fixture pins the GraphQL and MCP bound members and examples; the
architecture copy must agree with their policy window and profile narrowing.
"""

from copy import deepcopy
import json
import os
from pathlib import Path
import re
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[1]


def _docs_ebus_pin_root(repo: Path) -> Path | None:
    """Return the immutable public docs-ebus checkout, when it is present."""
    readme = repo / "README.md"
    pin = None
    if readme.is_file() and not readme.is_symlink():
        match = re.search(
            r"tree/([0-9a-f]{40})/protocols/modbus",
            readme.read_text(encoding="utf-8"),
        )
        if match is not None:
            pin = match.group(1)
    candidates = []
    if os.environ.get("DOCS_EBUS_PIN_ROOT"):
        candidates.append(Path(os.environ["DOCS_EBUS_PIN_ROOT"]))
    candidates.append(repo / "checkouts" / "docs-ebus-pin")
    candidates.append(repo.parent / "docs-ebus-pin")
    for candidate in candidates:
        if not candidate.is_dir() or candidate.is_symlink():
            continue
        if pin is None:
            return candidate
        result = subprocess.run(
            ["git", "-C", str(candidate), "rev-parse", "--verify", "HEAD"],
            check=False,
            capture_output=True,
            text=True,
        )
        if result.returncode == 0 and result.stdout.strip() == pin:
            return candidate
    return None


def _page(relative: str) -> Path:
    """Prefer a page in this tree. Pages that stay with another owner are read from the public pin."""
    local = ROOT / relative
    if local.is_file() and not local.is_symlink():
        return local
    pin = _docs_ebus_pin_root(ROOT)
    if pin is not None:
        pinned = pin / relative
        if pinned.is_file() and not pinned.is_symlink():
            return pinned
    return local
CONTRACT = json.loads(
    (ROOT / "tests/fixtures/system_config_bound_contract.json").read_text()
)

# Numeric policy and MCP examples retain the existing fixture contract.
CONTRACT["graphql_type"] = "ebusreg_system_config_bound"
CONTRACT["graphql_fields"] = {
    "min_c": "Float!", "max_c": "Float!", "narrowed_only": "Boolean!",
    "source": "String!", "reason": "String!", "profile": "String!",
}


def pages():
    return tuple(_page(name).read_text(encoding="utf-8") for name in (
        "api/graphql.md", "api/mcp.md", "architecture/b524-semantic-mapping.md"
    ))


def section(text, heading):
    return text.split(heading + "\n", 1)[1].split("\n## ", 1)[0]


def fields(text, name):
    block = re.search(r"type " + name + r" \{([^}]+)\}", text)
    assert block, name
    return dict(re.findall(r"^  (\w+): (\w+!?)", block[1], re.M))


def validate(graphql, mcp, architecture):
    assert fields(graphql, CONTRACT["graphql_type"]) == CONTRACT["graphql_fields"]
    assert fields(graphql, "ebusreg_system_config").get(
        "dhw_outdoor_bivalence_temperature_limit_bound") == (
        CONTRACT["graphql_type"]
    )
    mutation = section(graphql, "## Mutation Surface (Implemented)")
    assert (
        "  ebusreg_call(key: member_key_input!, input: String): tree_method_result\n"
        in mutation
    )
    validate_method_result(mutation)
    bound = section(graphql, "### System Config Write Bounds")
    payload = section(mcp, "## System Bound Payload Contract")
    for text in (bound, payload):
        for value in CONTRACT["sources"] + CONTRACT["reasons"]:
            assert f"`{value}`" in text, value
        assert f'`{CONTRACT["mcp_member"]}`' in text
    examples = [json.loads(block) for block in re.findall(
        r"```json\n(.*?)\n```", payload, re.S
    )]
    assert examples == CONTRACT["mcp_examples"]
    objects = [example["config"]["dhw_outdoor_bivalence_temperature_limit_bound"]
               for example in examples]
    for obj in objects:
        # Every member is always present; an unused text member is empty.
        assert obj.keys() == set(CONTRACT["mcp_fields"])
        assert CONTRACT["mcp_field_types"] == {"narrowed_only": "boolean"}
        assert type(obj["narrowed_only"]) is bool
        assert obj["narrowed_only"] == (obj["source"] == "controller_profile")
        assert (obj["profile"] != "") == (obj["source"] == "controller_profile")
        assert (obj["reason"] != "") == (obj["source"] == "unmatched_policy")
    normalized_bound = " ".join(bound.split())
    for alias in ("minC", "maxC", "narrowedOnly"):
        assert not re.search(r"^  " + alias + r":", graphql, re.M)
    normalized_payload = " ".join(payload.split())
    policy = CONTRACT["policy_window"]
    assert policy == {"min_c": -20, "max_c": 50}
    policy_min, policy_max = policy["min_c"], policy["max_c"]
    architecture_bound = " ".join(section(
        architecture, "## `ebus_v1_semantic_system_get`"
    ).split())
    for required in (
        f'`unknown_profile`, so every bound is the policy window `{policy_min}..{policy_max}`',
        f'never widen the policy window `{policy_min}..{policy_max}`',
        f'`min = max(profile min, {policy_min})`',
        f'`max = min(profile max, {policy_max})`',
        'An empty intersection falls back to `unmatched_policy` with reason `invalid_bound`;',
        f'The empty-intersection fallback bound is the policy window `{policy_min}..{policy_max}`.',
        'v1 clients see no change; narrowing applies only on a qualified profile match.',
        'The sole seeded BASV0 bound `-20..20` narrows the policy window on a qualified match.',
    ):
        assert required in architecture_bound, required
    for text in (normalized_bound, normalized_payload):
        assert ('The policy window equals the range the gateway accepted before '
                'profiles existed, so v1 clients see no change, and narrowing '
                'applies only on a qualified profile match (none is reachable '
                'until identities are acquired at discovery, gateway '
                '[#1034][gateway-bound-discovery]).') in text
        assert f'policy window `{policy_min}..{policy_max}`' in text
        assert f'`min = max(profile min, {policy_min})`' in text
        assert f'`max = min(profile max, {policy_max})`' in text
        assert (
            'The empty-intersection fallback bound is the policy window '
            f'`{policy_min}..{policy_max}`.'
        ) in text
    assert (
        'The effective bound is the intersection: '
        f'`min = max(profile min, {policy_min})` and '
        f'`max = min(profile max, {policy_max})`.'
    ) in normalized_bound
    assert ('An empty intersection falls back to `unmatched_policy` with '
            'reason `invalid_bound`.') in normalized_bound
    assert (
        'Its bound is a **Hypothesis** for the target installation and can '
        f'only narrow the policy window `{policy_min}..{policy_max}`: '
        f'`min = max(profile min, {policy_min})`, '
        f'`max = min(profile max, {policy_max})`.'
    ) in normalized_payload
    assert ('An empty intersection uses `unmatched_policy` with reason '
            '`invalid_bound`; otherwise the source and profile identity '
            'remain `controller_profile`.') in normalized_payload
    for obj in objects:
        if obj["source"] == "controller_profile":
            assert policy_min <= obj["min_c"] <= obj["max_c"] <= policy_max
            assert obj["narrowed_only"] is True
        else:
            assert obj["source"] == "unmatched_policy"
            assert obj["reason"] in CONTRACT["reasons"]
            assert {key: obj[key] for key in policy} == policy
    validate_intersection_cases(policy, policy_min, policy_max)
    assert '(with `profile` naming the matched identity' in normalized_bound
    assert '(with `reason` one of' in normalized_bound
    assert ('Before the first resolution, GraphQL and MCP return `null` for '
            '`dhw_outdoor_bivalence_temperature_limit_bound`.') in normalized_bound
    assert ('The `reason` of a profile bound and the `profile` of an unmatched '
            'policy are empty strings in GraphQL and MCP.') in normalized_bound
    assert ('Before the first resolution, MCP and GraphQL return `null` for '
            '`dhw_outdoor_bivalence_temperature_limit_bound`.') in normalized_payload
    assert ('The `reason` of a profile bound and the `profile` of an unmatched '
            'policy are empty strings in MCP and GraphQL.') in normalized_payload
    validate_served_names(graphql, mcp)
    inventory = mcp.split("## System Bound Payload Contract", 1)[0]
    for required in (
        '  - `set_system_config`\n',
        '`field` and `value`, both strings',
        '`meta.contract`', '`meta.consistency`', '`meta.data_timestamp`',
        '`meta.data_hash`', '`driver_method_call`', '`data.native`',
        '`{"success":true,"error":null}`', '`data.error`',
        '`success` false and an `error` naming the active bound',
        'top-level `error: null`', 'MCP `isError: false`',
        'controller profile <identity> allows [min, max]',
        'controller identity unmatched (<reason>): conservative policy bound',
    ):
        assert required in inventory, required
    for text in (normalized_bound, " ".join(inventory.split())):
        assert ('controller identity unmatched (<reason>): conservative policy '
                'bound [-20, 50] applies') in text


def validate_method_result(mutation):
    """The setting method reports its own outcome inside native."""
    result = fields(mutation, "tree_method_result")
    assert (result.get("native"), result.get("error")) == ("String", "String")
    normalized = " ".join(mutation.split())
    for required in ("`set_system_config`", '`{"success":true,"error":null}`',
                     "For a refused write `success` is false and `error` has the cause"):
        assert required in normalized, required


def validate_served_names(*texts):
    """A name that the driver does not serve stays out of the pages."""
    for text in texts:
        assert "dhw_bivalence_point" not in text
        assert "ebus_v1_" not in text


def validate_intersection_cases(policy, policy_min, policy_max):
    for case in CONTRACT["intersection_cases"]:
        profile = case["profile_window"]
        low = max(profile["min_c"], policy_min)
        high = min(profile["max_c"], policy_max)
        if low <= high:
            outcome = {"min_c": low, "max_c": high,
                       "source": "controller_profile", "narrowed_only": True}
        else:
            outcome = {**policy, "source": "unmatched_policy",
                       "reason": "invalid_bound", "narrowed_only": False}
        assert outcome == case["expected"], case


def test_documented_bound_contract():
    validate(*pages())


@pytest.mark.parametrize("field", ("min_c", "max_c", "narrowed_only"))
def test_rejects_removing_graphql_member(field):
    graphql, mcp, architecture = pages()
    graphql, count = re.subn(
        r"^  " + field + r": (?:Float|Boolean)!\n", "", graphql,
        count=1, flags=re.M,
    )
    assert count == 1
    with pytest.raises(AssertionError):
        validate(graphql, mcp, architecture)


@pytest.mark.parametrize("alias,scalar", (
    ("minC", "Float!"), ("maxC", "Float!"), ("narrowedOnly", "Boolean!"),
))
def test_rejects_restoring_graphql_alias(alias, scalar):
    graphql, mcp, architecture = pages()
    graphql = graphql.replace("type ebusreg_system_config_bound {",
        "type ebusreg_system_config_bound {\n  " + alias + ": " + scalar)
    with pytest.raises(AssertionError):
        validate(graphql, mcp, architecture)


@pytest.mark.parametrize("old", (
    "min_c", "max_c", "narrowed_only",
    "Boolean!", "ebusreg_system_config_bound",
    "dhw_outdoor_bivalence_temperature_limit_bound",
    "ebusreg_call", "set_system_config", "empty strings",
    "unknown_register", "unqualified_bound", "invalid_bound",
    "GraphQL and MCP return `null`", "(with `reason` one of",
    "v1 clients see no change", "qualified profile", "[-20, 50] applies",
    "policy window `-20..50`", "max(profile min, -20)",
    "min(profile max, 50)",
    "An empty intersection falls back to\n  `unmatched_policy` with reason `invalid_bound`.",
    "The empty-intersection fallback bound is the policy window `-20..50`.",
))
def test_rejects_graphql_contract_drift(old):
    graphql, mcp, architecture = pages()
    with pytest.raises((AssertionError, IndexError)):
        validate(graphql.replace(old, "renamed"), mcp, architecture)


@pytest.mark.parametrize("old", (
    "dhw_outdoor_bivalence_temperature_limit_bound", "narrowed_only", "min_c", "max_c",
    "source", "reason", "profile", "controller_profile", "unmatched_policy", "unknown_register",
    "unqualified_bound", "invalid_bound", "MCP and GraphQL return `null`",
    "isError: false", "empty strings", "set_system_config",
    "driver_method_call", "data.native",
    "v1 clients see no change", "qualified profile", "[-20, 50] applies",
    "policy window `-20..50`", "max(profile min, -20)",
    "min(profile max, 50)",
    "An empty\nintersection uses `unmatched_policy` with reason `invalid_bound`;",
    "The empty-intersection fallback bound is the policy window `-20..50`.",
))
def test_rejects_mcp_contract_drift(old):
    graphql, mcp, architecture = pages()
    with pytest.raises((AssertionError, IndexError)):
        validate(graphql, mcp.replace(old, "renamed"), architecture)


@pytest.mark.parametrize("replacement", (0, 1, "true", None))
def test_rejects_mcp_boolean_type_drift(replacement):
    graphql, mcp, architecture = pages()
    mcp = mcp.replace('"narrowed_only": true',
                      '"narrowed_only": ' + json.dumps(replacement))
    with pytest.raises(AssertionError):
        validate(graphql, mcp, architecture)


@pytest.mark.parametrize("page", (0, 1, 2), ids=("graphql", "mcp", "architecture"))
@pytest.mark.parametrize("old,new", (
    ("-20..50", "-20..20"),
    ("max(profile min, -20)", "max(profile min, -21)"),
    ("min(profile max, 50)", "min(profile max, 20)"),
    ("The empty-intersection fallback bound is the policy window `-20..50`.", ""),
))
def test_rejects_intersection_sentence_drift(page, old, new):
    documents = list(pages())
    assert old in documents[page]
    documents[page] = documents[page].replace(old, new)
    with pytest.raises(AssertionError):
        validate(*documents)


@pytest.mark.parametrize("row", range(len(CONTRACT["intersection_cases"])))
@pytest.mark.parametrize("field", ("min_c", "max_c", "source", "narrowed_only", "reason"))
def test_rejects_intersection_outcome_drift(monkeypatch, row, field):
    cases = deepcopy(CONTRACT["intersection_cases"])
    expected = cases[row]["expected"]
    if field in ("min_c", "max_c"):
        expected[field] += 1
    elif field == "narrowed_only":
        expected[field] = not expected[field]
    elif field == "source":
        expected[field] = ("unmatched_policy" if expected[field] ==
                           "controller_profile" else "controller_profile")
    elif field in expected:
        expected[field] = "unknown_profile"
    else:
        expected[field] = "invalid_bound"
    monkeypatch.setitem(CONTRACT, "intersection_cases", cases)
    with pytest.raises(AssertionError):
        validate(*pages())


@pytest.mark.parametrize("old,new", (
    ("every bound is the policy window `-20..50`", "every bound is the policy window `-20..20`"),
    ("never widen the policy window\n`-20..50`", "never widen the policy window\n`-20..20`"),
    ("reason `invalid_bound`", "reason `unknown_profile`"),
    ("`-20..20` narrows the policy window on a qualified match.",
     "equals the window, so numeric behaviour is unchanged."),
))
def test_rejects_architecture_contract_drift(old, new):
    graphql, mcp, architecture = pages()
    assert old in architecture
    with pytest.raises(AssertionError):
        validate(graphql, mcp, architecture.replace(old, new))


@pytest.mark.parametrize("page", (0, 1), ids=("graphql", "mcp"))
@pytest.mark.parametrize("retired", ("dhw_bivalence_point_bound",
                                     "ebus_v1_semantic_system_set_config"))
def test_rejects_name_that_is_not_served(page, retired):
    # Catches a page that names the bound or the setter as before the driver served them.
    documents = list(pages())
    documents[page] += "\nSee `" + retired + "`.\n"
    with pytest.raises(AssertionError):
        validate(*documents)


@pytest.mark.parametrize("member,value", (("profile", '"profile": ""'),
                                          ("reason", '"reason": ""')))
def test_rejects_omitted_empty_member(member, value):
    # Catches an example that omits a text member which the driver always writes.
    graphql, mcp, architecture = pages()
    assert mcp.count(value) == 1
    changed = re.sub(r",\s*" + re.escape(value) + r"|" + re.escape(value) + r",\s*", "", mcp, count=1)
    assert value not in changed
    with pytest.raises(AssertionError):
        validate(graphql, changed, architecture)
