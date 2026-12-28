"""Guard the page of the four semantic graph reads, not the gateway itself.

Each case changes one documented field and the checker must reject the page.
The fields, and the gateway or SemReg change that the case stands for:

- MCP tool name and GraphQL field name of each read: a renamed or swapped entry
- argument presence per read: an argument that becomes required, optional or gone
- entry kinds, directions and planes: a changed closed set
- result member names per read: a renamed member or one moved to another read
- cut identifier rule: a read answered from another cut than the pinned one
- catalog read: a cut identifier or a pin promised for the read that has none
- next page: a request that sends the token without the cut identifier
- retention: another number of kept cuts or another time
- listener: a kept earlier cut promised where only the newest cut is served
- omission reasons: a renamed or missing reason
- frontier reasons and entry status: a renamed value
- absence: an unknown relation presented as absent
- conflict: a candidate chosen or removed, a non-coherent relation shown as current
- coherence values and finding kinds: a changed closed set
- bounds: page size, depth, fan-out, resources, relations, frontier, cut members
- error identifiers: a renamed or missing identifier
- malformed GraphQL requests: a code promised where the schema check refuses first
- GraphQL variables: a refusal promised where the gateway converts the value
- authority: a result that grants a command
- example identifiers: an installation identity in place of a pseudonym
"""
from __future__ import annotations

import json
from pathlib import Path
import re
from unittest.mock import patch

from graphql import GraphQLError, GraphQLInt, GraphQLString, build_schema, graphql_sync
from markdown_it import MarkdownIt
import pytest


ROOT = Path(__file__).resolve().parents[1]
DOCUMENT = ROOT / "api/semantic-graph-read.md"
TEXT = DOCUMENT.read_text(encoding="utf-8")

READS = [
    ("Listing", "semantic_resources", "semantic_v1_resources_list", "ENT-2"),
    ("Traversal", "semantic_traversal", "semantic_v1_traverse", "TRV-1 to TRV-8"),
    ("Lens retrieval", "semantic_lens", "semantic_v1_lens_get", "LRS-1 to LRS-6"),
    ("Element catalog", "semantic_element_catalog", "semantic_v1_catalog_get", "API-3"),
]
# argument: (listing, traversal, lens)
ARGUMENTS = {
    "page_size": ("required", "required", "required"),
    "page_token": ("optional", "optional", "optional"),
    "cut_id": ("optional", "optional", "optional"),
    "kind": ("optional", "no", "no"),
    "plane": ("optional", "no", "no"),
    "entry": ("no", "required", "required"),
    "direction": ("no", "required", "required"),
    "depth": ("no", "required", "required"),
    "lens": ("no", "optional", "required"),
    "planes": ("no", "optional", "no"),
    "definitions": ("no", "optional", "no"),
}
# member: names per read, in the order of the page
MEMBERS = {
    "Cut identifier": (["cut_id"], ["cut_id"], ["cut.cut_id"]),
    "Completeness": (["completeness"], ["completeness"], ["cut.completeness"]),
    "Assets in the cut": (["members"], ["members"], ["cut.members"]),
    "Assets left out, with the reason": (["not_included"], ["not_included"], ["cut.not_included"]),
    "Catalog digest": (["catalog"], ["catalog"], ["catalog"]),
    "Resources": (["resources"], ["resources", "depth"], ["resources", "depth", "asset_id", "resource"]),
    "Relations": ([], ["relations"], ["relations", "coherence", "in_plane"]),
    "Values": ([], [], ["facts", "services", "capabilities"]),
    "Statements that a relation does not exist": ([], [], ["absences"]),
    "Problems found in the cut": ([], [], ["findings"]),
    "Where the walk stopped": ([], ["frontier"], ["frontier"]),
    "Next page": (["next_page"], ["next_page"], ["next_page"]),
}
ENTRY_KINDS = ["resource", "lens_roots", "sites"]
OMISSIONS = ["source_unavailable", "publication_withheld", "excluded", "ungraphed"]
BOUNDS = [
    ("`page_size`", "1 to 4096"),
    ("`depth`", "The depth of the lens; 32 for a lens that states none and for planes"),
    ("Relations followed per resource and definition", "256"),
    ("Resources in one walk", "4096"),
    ("Relations in one walk", "8192"),
    ("Entries in `frontier`", "4096"),
    ("Assets in one cut", "256"),
]
ERRORS = [
    "invalid_value", "invalid_enum", "missing_member", "membership_missing",
    "dangling_reference", "bounds_exceeded", "revision_conflict",
]
CLAUSES = (
    "`outgoing`, `incoming` or `both`, along the relation's own `from` and `to`",
    "The planes are `physical`, `energy`, `hydraulic`, `control`, `diagnostic` and `provenance`.",
    "A traversal names either `lens` or `planes`, never both.",
    "For one cut and one request both surfaces carry the same canonical record (API-2).",
    "A listing, a traversal and a lens retrieval are each answered from one graph cut and carry its identifier (CUT-1).",
    "The catalog read carries no cut identifier and cannot be pinned to a cut.",
    "Its `digest` identifies the catalog. A result that was read with the same catalog has the same value in `catalog`.",
    "A client must not combine parts of two cuts in one answer, one page sequence or one object of its own.",
    "repeat the same request with `page_token` set to `next_page` and `cut_id` set to the cut identifier of the page that gave the token:",
    "`cut_id` of a listing or a traversal, `cut.cut_id` of a lens.",
    "The token belongs to its cut and its request.",
    "without `cut_id` the read takes the newest cut, and the token of an earlier cut is refused with `revision_conflict`.",
    "at most 8 cuts, each for at most 120 seconds after it stopped being the newest (CUT-3).",
    "The gateway never answers from another cut instead.",
    "The machine-to-machine listener serves the newest cut only and refuses a kept earlier cut too;",
    "`completeness` is `complete` or `partial`.",
    "Present such a result as partial (CUT-4).",
    "reason `depth_limit` or `fanout_limit` and the number of relations `not_followed` (TRV-6).",
    "`entry_status` is `no_site` when the installation has no site and `no_lens_root` when no resource is a root of the lens.",
    "When a result has neither a relation nor such a statement, the relation is unknown, not absent (LRS-3).",
    "A lens shows candidates that disagree, with their `conflicts`. No candidate is chosen or removed.",
    "A relation is a current edge only when its `state` is `qualified` and its `coherence` is `coherent`.",
    "with `in_plane: false`; they add no resource (LRS-2).",
    "The other values of `coherence` are `stale`, `dangling`, `outside_cut`, `excluded` and `conflict`.",
    "`duplicate_identity`, `same_unit`, `contradicted_absence`, `anchor_parent_unresolved` or `ungraphed`.",
    "Beyond a bound the read is refused with `bounds_exceeded`.",
    "GraphQL gives it as `errors[].extensions.code` when the read itself refuses the request.",
    "GraphQL checks the request against the schema before the read runs.",
    "An unknown argument or input member, a missing required argument and a literal of another type fail there.",
    "Such an answer has `data: null` and errors without `extensions.code`, so a client must not wait for `invalid_value`.",
    "The local `/graphql` endpoint converts it to the declared type, and the read runs with the converted value.",
    "For an `Int!` variable, `\"4\"` is read as 4, `4.7` as 4 and `true` as 1.",
    "For a `String` variable, `5` is read as `\"5\"`.",
    "Only a value that cannot be converted, such as `\"x\"` for an `Int!`, fails before the read.",
    "A client must not rely on a refusal of a variable of another type.",
    "MCP only: an argument is unknown or has another type, or `page_size` is absent",
    "The two GraphQL examples are for the local `/graphql` endpoint.",
    "It grants no command (LRS-5). A change of a setting goes to the owner of the setting:",
)


def normalized(text: str) -> str:
    return " ".join(text.split())


def visible(text: str) -> str:
    """Return the rendered prose and table text, without fences and raw HTML."""
    parts = []
    for token in MarkdownIt("commonmark").parse(text):
        if token.type != "inline":
            continue
        parts.append("".join(
            f"`{child.content}`" if child.type == "code_inline" else
            "\n" if child.type in ("softbreak", "hardbreak") else child.content
            for child in token.children or () if child.type != "html_inline"
        ))
    return normalized(" ".join(parts))


def table(text: str, header: str) -> list[list[str]]:
    match = re.search(r"^" + re.escape(header) + r"\n\|(?: -+ \|)+\n((?:\|.*\n)+)", text, re.M)
    assert match is not None, f"missing table: {header}"
    assert normalized(header) in visible(text), f"hidden table: {header}"
    return [[cell.strip() for cell in line.strip("|").split("|")] for line in match[1].splitlines()]


def codes(cell: str) -> list[str]:
    return re.findall(r"`([^`]+)`", cell)


def validate(text: str) -> None:
    rows = table(text, "| Read | GraphQL field | MCP tool | Rule |")
    assert [(a, *codes(b), *codes(c), d) for a, b, c, d in rows] == READS
    rows = table(text, "| Argument | Listing | Traversal | Lens | Meaning |")
    assert {codes(row[0])[0]: tuple(row[1:4]) for row in rows} == ARGUMENTS
    assert len(rows) == len(ARGUMENTS)
    rows = table(text, "| Member | Listing | Traversal | Lens |")
    assert {row[0]: tuple(codes(cell) for cell in row[1:]) for row in rows} == MEMBERS
    assert len(rows) == len(MEMBERS)
    rows = table(text, "| `entry.kind` | Starts from |")
    assert [codes(row[0])[0] for row in rows] == ENTRY_KINDS
    rows = table(text, "| Reason | Meaning |")
    assert [codes(row[0])[0] for row in rows] == OMISSIONS
    rows = table(text, "| Bound | Value |")
    assert [tuple(row) for row in rows] == BOUNDS
    rows = table(text, "| Identifier | Cause |")
    assert [codes(row[0])[0] for row in rows] == ERRORS
    prose = visible(text)
    for clause in CLAUSES:
        assert normalized(clause) in prose, f"Missing contract clause: {clause}"
    fences = re.findall(r"```(\w+)\n(.*?)\n```", text, re.S)
    refusal, *calls = [json.loads(body) for language, body in fences if language == "json"]
    assert refusal["data"] is None and len(refusal["errors"]) == 1
    assert set(refusal["errors"][0]) == {"message", "locations"}, "a schema error carries no code"
    assert '"page_size" of type "Int!" is required' in refusal["errors"][0]["message"]
    assert calls[0]["name"] == "semantic_v1_resources_list"
    assert set(calls[0]["arguments"]) <= set(ARGUMENTS)
    result = calls[1]
    assert result["completeness"] == "partial"
    assert [row["reason"] for row in result["not_included"]] == ["source_unavailable"]
    assert re.fullmatch(r"<[a-z-]+>", result["cut_id"])
    for member in result["members"] + result["not_included"]:
        assert re.fullmatch(r"asset:(?:a|b|omitted)", member["asset_id"])
    assert not re.search(r"\b[0-9a-f]{40,64}\b", text), "published digest"
    queries = [body for language, body in fences if language == "graphql"]
    assert [re.search(r"\{\s*(\w+)\(", query)[1] for query in queries] == [
        "semantic_lens", "semantic_traversal",
    ]


def test_page_matches_the_reads() -> None:
    validate(TEXT)


@pytest.mark.parametrize("clause", CLAUSES)
@pytest.mark.parametrize("replacement", ("omitted", "<!-- {clause} -->", "\n\n```text\n{clause}\n```\n\n"))
def test_missing_or_hidden_clause_is_rejected(clause: str, replacement: str) -> None:
    pattern = r"\s+".join(re.escape(word) for word in clause.split())
    match = re.search(pattern, TEXT)
    assert match is not None
    changed = TEXT[:match.start()] + replacement.format(clause=normalized(clause)) + TEXT[match.end():]
    with pytest.raises(AssertionError):
        validate(changed)


@pytest.mark.parametrize("name", [name for read in READS for name in read[1:3]])
def test_renamed_read_is_rejected(name: str) -> None:
    with pytest.raises(AssertionError):
        validate(TEXT.replace(f"`{name}`", f"`{name}_v2`"))


@pytest.mark.parametrize("argument", ARGUMENTS)
@pytest.mark.parametrize("column", (0, 1, 2))
def test_changed_argument_presence_is_rejected(argument: str, column: int) -> None:
    line = next(line for line in TEXT.splitlines() if line.startswith(f"| `{argument}` | "))
    cells = line.split(" | ")
    cells[column + 1] = "no" if cells[column + 1] != "no" else "required"
    with pytest.raises(AssertionError):
        validate(TEXT.replace(line, " | ".join(cells)))


@pytest.mark.parametrize("member", MEMBERS)
def test_removed_result_member_is_rejected(member: str) -> None:
    line = next(line for line in TEXT.splitlines() if line.startswith(f"| {member} | "))
    with pytest.raises(AssertionError):
        validate(TEXT.replace(line + "\n", ""))


@pytest.mark.parametrize("bound,value", BOUNDS)
def test_changed_bound_is_rejected(bound: str, value: str) -> None:
    row = f"| {bound} | {value} |"
    assert TEXT.count(row) == 1
    changed = re.sub(r"\d+(?=\D*$)", lambda match: str(int(match[0]) * 2), row)
    assert changed != row
    with pytest.raises(AssertionError):
        validate(TEXT.replace(row, changed))


@pytest.mark.parametrize("identifier", ERRORS + OMISSIONS + ENTRY_KINDS)
def test_renamed_identifier_is_rejected(identifier: str) -> None:
    row = f"\n| `{identifier}` | "
    assert row in TEXT
    with pytest.raises(AssertionError):
        validate(TEXT.replace(row, f"\n| `{identifier}_other` | "))


@pytest.mark.parametrize("old,new", (
    ('"asset_id": "asset:a", "snapshot_id"', '"asset_id": "asset:site-7", "snapshot_id"'),
    ('"completeness": "partial"', '"completeness": "complete"'),
    ('"cut_id": "<cut-digest>"', '"cut_id": "sha256:1"'),
))
def test_example_drift_is_rejected(old: str, new: str) -> None:
    assert old in TEXT
    with pytest.raises(AssertionError):
        validate(TEXT.replace(old, new))


def test_published_digest_is_rejected() -> None:
    with pytest.raises(AssertionError):
        validate(TEXT + "\n" + "a" * 64 + "\n")


# The arguments of the merged gateway schema (addSemanticGraphQueries).
SCHEMA = build_schema("""
input semantic_graph_entry_input { kind: String!, resource: String, lens: String }
input semantic_graph_pack_ref_input { id: String!, version: String! }
input semantic_graph_element_owner_input {
  kind: String!, pack: semantic_graph_pack_ref_input, contract: String, repository: String
}
input semantic_graph_element_ref_input {
  id: String!, version: String!, owner: semantic_graph_element_owner_input!
}
type Query {
  semantic_resources(
    cut_id: String, page_size: Int!, page_token: String, kind: String, plane: String
  ): String
  semantic_traversal(
    cut_id: String, page_size: Int!, page_token: String, entry: semantic_graph_entry_input!,
    direction: String!, depth: Int!, lens: String, planes: [String!],
    definitions: [semantic_graph_element_ref_input!]
  ): String
  semantic_lens(
    cut_id: String, page_size: Int!, page_token: String, entry: semantic_graph_entry_input!,
    direction: String!, depth: Int!, lens: String!
  ): String
  semantic_element_catalog: String
}
""")


def gateway_int(value: object) -> int:
    """Convert a variable as coerceInt of the gateway's graphql-go does.

    graphql-core refuses such a value, so its own rule would prove a refusal that
    the gateway does not make. Literals follow the same rule in both libraries.
    """
    if isinstance(value, (bool, int, float, str)):
        try:
            number = float(value)
        except ValueError:
            number = float("nan")
        if -2**31 <= number <= 2**31 - 1:
            return int(number)
    raise GraphQLError(f'Expected type "Int", found "{value}".')


def gateway_string(value: object) -> str:
    """Convert a scalar variable as coerceString of graphql-go does."""
    return str(value).lower() if isinstance(value, bool) else str(value)


def execute_with_arguments(query: str, variables: dict | None = None) -> tuple[object, list[tuple[str, dict]]]:
    reads: list[tuple[str, dict]] = []

    def resolver(name: str):
        def read(_info, **arguments):
            reads.append((name, arguments))
            return "{}"
        return read

    root = {name: resolver(name) for _, name, _, _ in READS}
    with patch.object(GraphQLInt, "parse_value", gateway_int), \
            patch.object(GraphQLString, "parse_value", gateway_string):
        return graphql_sync(SCHEMA, query, root, variable_values=variables), reads


def execute(query: str, variables: dict | None = None) -> tuple[object, list[str]]:
    result, reads = execute_with_arguments(query, variables)
    return result, [name for name, _ in reads]


@pytest.mark.parametrize("field,column", (
    ("semantic_resources", 0), ("semantic_traversal", 1), ("semantic_lens", 2),
))
def test_argument_table_matches_the_graphql_schema(field: str, column: int) -> None:
    arguments = SCHEMA.query_type.fields[field].args
    presence = {name: "required" if str(argument.type).endswith("!") else "optional"
                for name, argument in arguments.items()}
    assert presence == {name: row[column] for name, row in ARGUMENTS.items() if row[column] != "no"}


@pytest.mark.parametrize("query,variables", (
    ("{ semantic_resources }", None),
    ("{ semantic_resources(page_size: 4, asset_ref: 1) }", None),
    ('{ semantic_resources(page_size: "4") }', None),
    ("query($n: Int!) { semantic_resources(page_size: $n) }", {}),
    ("query($n: Int!) { semantic_resources(page_size: $n) }", {"n": None}),
    ("query($n: Int!) { semantic_resources(page_size: $n) }", {"n": "x"}),
    ("query($n: Int!) { semantic_resources(page_size: $n) }", {"n": [4]}),
    ('{ semantic_lens(lens: "l", entry: {kind: "sites"}, direction: "both", page_size: 1) }', None),
    ('{ semantic_lens(lens: "l", entry: {kind: "sites", x: "y"}, direction: "both", depth: 1, page_size: 1) }', None),
    ("{ semantic_element_catalog(page_size: 1) }", None),
    ('{ semantic_element_catalog(cut_id: "c") }', None),
))
def test_malformed_graphql_request_fails_before_the_read_without_a_code(query: str, variables) -> None:
    result, reads = execute(query, variables)
    assert result.data is None and result.errors and reads == []
    assert all("code" not in (error.extensions or {}) for error in result.errors)


# Outcomes of graphql-go for the same requests.
@pytest.mark.parametrize("declared,argument,value,converted", (
    ("Int!", "page_size", "4", 4),
    ("Int!", "page_size", 4.7, 4),
    ("Int!", "page_size", True, 1),
    ("String", "kind", 5, "5"),
))
def test_variable_of_another_type_is_converted_and_reaches_the_read(declared, argument, value, converted) -> None:
    size = "" if argument == "page_size" else "page_size: 1, "
    query = f"query($v: {declared}) {{ semantic_resources({size}{argument}: $v) }}"
    result, reads = execute_with_arguments(query, {"v": value})
    assert not result.errors
    assert [(name, arguments[argument]) for name, arguments in reads] == [("semantic_resources", converted)]


def test_refusal_promised_for_every_value_of_another_type_is_rejected() -> None:
    promised = TEXT.replace("a literal of another type", "a value of another type", 1)
    assert promised != TEXT
    with pytest.raises(AssertionError):
        validate(promised)


def test_cut_identifier_is_promised_only_for_the_reads_that_take_one() -> None:
    fields = SCHEMA.query_type.fields
    assert [name for _, name, _, _ in READS if "cut_id" in fields[name].args] == [
        "semantic_resources", "semantic_traversal", "semantic_lens",
    ]
    assert not re.search(r"\b(?:every|each|all|any)(?: \w+)? reads? (?:is|are) answered", visible(TEXT), re.I)
    catalog = re.search(r"^The catalog result has (.*?)\.", TEXT, re.M | re.S)
    assert codes(catalog[1]) == ["digest", "status", "planes", "lenses", "entries", "field_metadata"]


def test_documented_graphql_examples_reach_the_read() -> None:
    queries = re.findall(r"```graphql\n(.*?)\n```", TEXT, re.S)
    assert [execute(query)[1] for query in queries] == [["semantic_lens"], ["semantic_traversal"]]


def test_code_promised_for_a_schema_error_is_rejected() -> None:
    promised = TEXT.replace(
        '"locations": [{"line": 1, "column": 2}]',
        '"locations": [{"line": 1, "column": 2}], "extensions": {"code": "invalid_value"}', 1)
    assert promised != TEXT
    with pytest.raises(AssertionError):
        validate(promised)
