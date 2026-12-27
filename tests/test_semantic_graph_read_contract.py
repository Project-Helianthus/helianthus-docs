"""Guard the page of the four semantic graph reads, not the gateway itself.

Each case changes one documented field and the checker must reject the page.
The fields, and the gateway or SemReg change that the case stands for:

- MCP tool name and GraphQL field name of each read: a renamed or swapped entry
- argument presence per read: an argument that becomes required, optional or gone
- entry kinds, directions and planes: a changed closed set
- result member names per read: a renamed member or one moved to another read
- cut identifier rule: a read answered from another cut than the pinned one
- next page: a request that sends the token without the cut identifier
- retention: another number of kept cuts or another time
- omission reasons: a renamed or missing reason
- frontier reasons and entry status: a renamed value
- absence: an unknown relation presented as absent
- conflict: a candidate chosen or removed, a non-coherent relation shown as current
- coherence values and finding kinds: a changed closed set
- bounds: page size, depth, fan-out, resources, relations, frontier, cut members
- error identifiers: a renamed or missing identifier
- authority: a result that grants a command
- example identifiers: an installation identity in place of a pseudonym
"""
from __future__ import annotations

import json
from pathlib import Path
import re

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
    "Every read is answered from one graph cut and carries its identifier (CUT-1).",
    "A client must not combine parts of two cuts in one answer, one page sequence or one object of its own.",
    "repeat the same request with `page_token` set to `next_page` and `cut_id` set to the cut identifier of the page that gave the token:",
    "`cut_id` of a listing or a traversal, `cut.cut_id` of a lens.",
    "The token belongs to its cut and its request.",
    "without `cut_id` the read takes the newest cut, and the token of an earlier cut is refused with `revision_conflict`.",
    "at most 8 cuts, each for at most 120 seconds after it stopped being the newest (CUT-3).",
    "The gateway never answers from another cut instead.",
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
    calls = [json.loads(body) for language, body in fences if language == "json"]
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
