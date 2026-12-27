"""Pin the northbound output hook page.

Each case changes one field of the admission the page states. The checker
must reject that page. Fields and the wording change each case catches:

- direction: accepting `output` on a southbound descriptor
- spelling: accepting a name other than `output`
- cardinality: accepting more than the single name `output`
- hook version: accepting `output` at a version other than `1`
- absent version: accepting an `output` declaration with no version
- empty list: refusing an empty hook list
- wrong direction: admitting `output` on a descriptor that is not northbound
- reserved names: refusing `mcp`, `setup`, `portal`, `semantic` or `evidence`
- reserved version: accepting a reserved name at a version other than `1`
- reserved count: accepting a reserved name twice
- reserved direction: binding the reserved names to one direction
- mixed list: accepting `output` beside a reserved name
- repeated output: accepting `output` twice
- other names: accepting a name that is neither `output` nor reserved
- refusal effect: installing a partial registry
- retained state: discarding last-known-good state
- publication: treating registration as publication of a fact
- lifecycle owner: moving start or stop off the driver manager
- disabled: starting a disabled descriptor
- health observed state: dropping observed state from the snapshot
- health reason: dropping reason from the snapshot
- health flag: dropping the safety-quarantine flag
- full driver object: reducing the MCP driver object to the three indicators
- reduced object: defining a separate reduced health object
- health surface: adding a second health API
- health GraphQL: naming a lifecycle GraphQL read for the snapshot
- health authority: citing the superseded driver runtime API page instead of
  the MCP lifecycle contract
- semantic source: an output that reads a source other than SemReg
- partner change: a change that does not go to the owner of the setting
- process: an output that runs outside the gateway process
- gateway mapping: a mapping or feed held by the gateway
- output rows: a changed driver, instance, served data or build of an output
- lens: restating the lens rules
- device choice: a gateway that chooses what is published
- provenance label: dropping Proven, naming a Hypothesis, or emptying Unknown
- precedence: letting the lifecycle page's rule win for `output`
- precedence scope: widening this page beyond the single name `output`
- precedence remainder: lifting the lifecycle rule for other names
- host instances: a repeated pair in the flag shown as one refused instance
- owner narrowing: the lifecycle page drops, hides, moves or widens the
  statement on `output` right after its hook admission paragraph
"""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scripts import check_northbound_output_hook as checker


ROOT = Path(__file__).resolve().parents[1]
TEXT = (ROOT / checker.DOCUMENT).read_text(encoding="utf-8")
OWNER_TEXT = (ROOT / checker.OWNER_DOCUMENT).read_text(encoding="utf-8")
NARROWING = checker.OWNER["paragraph"]
BLOCKS = [block for blocks in checker.REQUIREMENTS.values() for block in blocks]

# (field, exact wording, replacement that weakens that field)
MUTATIONS = (
    ("direction", "A northbound descriptor may register", "A southbound descriptor may register"),
    ("spelling", "may register the hook spelling `output`", "may register the hook spelling `outputs`"),
    ("cardinality", "single name on the hook list", "first of several names on the hook list"),
    ("hook version", "hook version `1`, the only supported\nversion", "any hook version, each a supported\nversion"),
    ("absent version", "with no version or with any other version\nfails", "with any other version\nfails"),
    ("empty list", "An empty hook\nlist remains a valid registration", "An empty hook\nlist is refused"),
    ("wrong direction", "on a descriptor that is not northbound is refused", "on a descriptor that is not northbound is accepted"),
    ("reserved names", "`evidence` are\nadmitted once each", "`evidence` are\nunimplemented once each"),
    ("reserved version", "once each at version `1`", "once each at any version"),
    ("reserved count", "once each at version `1`", "each at version `1`"),
    ("reserved direction", "on every direction and in any combination", "on southbound only"),
    ("mixed list", "beside a reserved name fails as unimplemented", "beside a reserved name is accepted"),
    ("repeated output", "twice fails as a duplicate", "twice is accepted"),
    ("other names", "reserved names fails as unknown", "reserved names is accepted"),
    ("refusal effect", "admits nothing", "installs a partial registry"),
    ("retained state", "last-known-good state unchanged", "last-known-good state discarded"),
    ("publication", "does not by itself publish a fact", "publishes a fact"),
    ("lifecycle owner", "existing driver-manager lifecycle", "a second lifecycle owner"),
    ("disabled", "A disabled\ndescriptor does not start", "A disabled\ndescriptor starts"),
    ("health observed state", "observed state, reason and", "reason and"),
    ("health reason", "observed state, reason and", "observed state and"),
    ("health flag", "the safety-quarantine flag", "a fresh counter"),
    ("health surface", "and no second\nhealth API.", "and a second\nhealth API reports liveness."),
    ("health GraphQL", "There is no lifecycle GraphQL API", "GraphQL also reads that snapshot"),
    ("health MCP read", "existing MCP driver object", "existing MCP and GraphQL surfaces"),
    ("full driver object", "which keeps every\nmember that contract lists", "which keeps only these\nthree members"),
    ("reduced object", "this page defines no reduced object", "this page defines a reduced object"),
    ("semantic source", "It takes its semantic data from SemReg only", "It may take its semantic data from a native registry"),
    ("partner change", "it goes to\nthe owner of the setting", "it goes to\nthe native device"),
    ("process", "Both run in the gateway process", "Both run in a second process"),
    ("gateway mapping", "holds no mapping, target table or feed for either", "holds the mapping of both"),
    ("output rows eeBUS driver", "| eeBUS | `eebusreg`, instance `eebus.primary` |", "| eeBUS | `eebus`, instance `eebus.primary` |"),
    ("output rows eeBUS node", "on the same node that reads the partner", "on a second node"),
    ("output rows Matter driver", "| Matter | `matter`, the bridge of `helianthus-matterreg` |", "| Matter | `matter`, a gateway feed |"),
    ("output rows Matter build", "Builds without the tag `nomatter`", "Every gateway build"),
    ("lens", "does not restate the lens rules", "restates the lens rules"),
    ("device choice", "decided by the mapping of its driver, not by the gateway", "decided by the gateway"),
    ("provenance Proven", "**Proven** means a fact", "**Proven** names nothing"),
    ("provenance Hypothesis", "**Hypothesis** names nothing on this page", "**Hypothesis** names a second hook on this page"),
    ("provenance Unknown", "**Unknown** names what a", "**Unknown** names nothing; a"),
    ("precedence", "this page takes\nprecedence over that rule", "that rule takes\nprecedence over this page"),
    ("precedence scope", "page owns one name only", "page owns every name"),
    ("precedence remainder", "that rule stands unchanged", "that rule no longer applies"),
)


class NorthboundOutputHookTest(unittest.TestCase):
    def test_repository_matches_pin(self) -> None:
        self.assertEqual(checker.validate(TEXT), [])

    def test_each_block_is_visible_once(self) -> None:
        for block in BLOCKS:
            with self.subTest(block=block[:48]):
                self.assertEqual(TEXT.count(block), 1)
                self.assertTrue(checker.validate(TEXT.replace(block, "")))
                fenced = TEXT.replace(block, f"```text\n{block}\n```")
                self.assertTrue(checker.validate(fenced))
                hidden = TEXT.replace(block, f"<!--\n{block}\n-->")
                self.assertTrue(checker.validate(hidden))
                relocated = TEXT.replace(block, "") + "\n\n## Other\n\n" + block
                self.assertTrue(checker.validate(relocated))

    def test_field_mutations(self) -> None:
        for field, before, after in MUTATIONS:
            with self.subTest(field=field):
                self.assertIn(before, TEXT)
                self.assertEqual(TEXT.count(before), 1)
                self.assertTrue(checker.validate(TEXT.replace(before, after)))

    def test_added_graphql_health_claim(self) -> None:
        for claim in (
            "That snapshot is also the health read on GraphQL.",
            "```text\nignored\n```\n\nA GraphQL query returns the observed state.",
        ):
            with self.subTest(claim=claim[:32]):
                errors = checker.validate(TEXT + "\n" + claim + "\n")
                self.assertTrue(any(e.startswith("GraphQL health claim") for e in errors))

    def test_health_authority_is_mcp_contract(self) -> None:
        authority = "(../api/mcp.md#g5-runtime-lifecycle-mcp-contract-d4)"
        self.assertEqual(TEXT.count(authority), 1)
        self.assertNotIn(checker.SUPERSEDED, TEXT)
        for claim in (
            TEXT.replace(authority, "(../api/driver-runtime-v1.md)"),
            TEXT + "\nSee the [driver API](../api/driver-runtime-v1.md).\n",
        ):
            with self.subTest(claim=claim[-48:]):
                errors = checker.validate(claim)
                self.assertTrue(
                    any(e.startswith("superseded authority cited") for e in errors)
                )

    def test_rewrapping_stays_valid(self) -> None:
        changed = TEXT
        for block in BLOCKS:
            changed = changed.replace(block, checker.normalize(block))
        self.assertEqual(checker.validate(changed), [])

    def test_missing_section(self) -> None:
        for heading in checker.REQUIREMENTS:
            with self.subTest(heading=heading):
                before, section = TEXT.split(f"## {heading}\n\n", 1)
                parts = section.split("\n## ", 1)
                remainder = "\n## " + parts[1] if len(parts) == 2 else ""
                self.assertTrue(checker.validate(before + remainder))

    def test_owner_states_narrowing(self) -> None:
        self.assertEqual(TEXT.count("hook version `1`"), 1)
        self.assertEqual(OWNER_TEXT.count(NARROWING), 1)
        self.assertEqual(checker.validate_owner(OWNER_TEXT), [])
        rule = checker.REGISTRATION[checker.OWNER["follows"]]
        moved = OWNER_TEXT.replace(NARROWING, "").replace(rule, NARROWING + "\n\n" + rule)
        for name, changed in (
            ("dropped", OWNER_TEXT.replace(NARROWING, "")),
            ("hidden", OWNER_TEXT.replace(NARROWING, f"<!--\n{NARROWING}\n-->")),
            ("fenced", OWNER_TEXT.replace(NARROWING, f"```text\n{NARROWING}\n```")),
            ("moved", moved),
            ("version", OWNER_TEXT.replace("alone at hook version `1`", "alone at any hook version")),
            ("direction", OWNER_TEXT.replace("a northbound descriptor may", "any descriptor may")),
            ("remainder", OWNER_TEXT.replace("descriptor direction is refused", "descriptor direction is accepted")),
        ):
            with self.subTest(owner=name):
                self.assertNotEqual(changed, OWNER_TEXT)
                self.assertTrue(checker.validate_owner(changed))

    def test_cli(self) -> None:
        checker_path = ROOT / "scripts" / "check_northbound_output_hook.py"
        weakened = TEXT.replace("hook version `1`, the only supported", "any hook version, each a supported")
        owner_dropped = OWNER_TEXT.replace(NARROWING, "")
        with tempfile.TemporaryDirectory(prefix="northbound-output-hook-") as tmp:
            root = Path(tmp)
            document = root / checker.DOCUMENT
            document.parent.mkdir(parents=True)
            owner = root / checker.OWNER_DOCUMENT
            owner.parent.mkdir(parents=True, exist_ok=True)
            for text, owner_text, expected in (
                (TEXT, OWNER_TEXT, 0),
                (weakened, OWNER_TEXT, 1),
                (TEXT, owner_dropped, 1),
            ):
                document.write_text(text, encoding="utf-8")
                owner.write_text(owner_text, encoding="utf-8")
                result = subprocess.run(
                    [sys.executable, str(checker_path), "--root", str(root)],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(result.returncode, expected, result.stderr)

    def test_cli_missing_page(self) -> None:
        checker_path = ROOT / "scripts" / "check_northbound_output_hook.py"
        with tempfile.TemporaryDirectory(prefix="northbound-output-hook-") as tmp:
            result = subprocess.run(
                [sys.executable, str(checker_path), "--root", tmp],
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(result.returncode, 1)
        self.assertIn("missing architecture/northbound-output-hook.md", result.stderr)
        self.assertIn("missing architecture/runtime-driver-lifecycle.md", result.stderr)


class DriverHostCompositionTest(unittest.TestCase):
    """The host page separates a refused flag from a refused instance.

    A repeated pair inside `-host-instances` stops the gateway at its command
    line, so it is not one of the refusals that the runtime list shows.
    """

    PAGE = " ".join(
        (ROOT / "architecture/driver-host-composition.md").read_text(encoding="utf-8").split()
    )
    SINGLE = "When the flag is accepted, the gateway refuses single instances and starts the others in these cases:"

    def test_repeated_pair_refuses_the_whole_flag(self) -> None:
        self.assertEqual(self.PAGE.count(self.SINGLE), 1)
        whole = self.PAGE.split(self.SINGLE)[0]
        self.assertIn(
            "It refuses the whole flag when the array is malformed or repeats a kind and instance pair. "
            "The gateway then does not start: no driver runs, and there is no runtime list",
            whole,
        )

    def test_single_refusals_start_the_others(self) -> None:
        self.assertEqual(self.PAGE.count(self.SINGLE), 1)
        cases = self.PAGE.split(self.SINGLE)[1].split("A refused instance stays visible")[0]
        self.assertEqual(
            [case.strip(" .;") for case in cases.split(" - ")[1:]],
            [
                "another flag already configures the kind and instance pair; that instance stays",
                "the factory refuses the configuration",
                "two instances claim one transport and one of the claims is `exclusive`; both are refused",
            ],
        )

    def test_refused_repeat_has_its_own_driver_id(self) -> None:
        self.assertEqual(self.PAGE.count("A refused instance stays visible"), 1)
        visible = self.PAGE.split("A refused instance stays visible")[1].split("### Another host")[0]
        for statement in (
            "The runtime list names an entry by its `driver_id`, not by its kind and instance",
            "An entry of `-host-instances`, accepted or refused, has the `driver_id` `host.instance.<digest>`. "
            'The digest is the lowercase SHA-256 of the compact JSON array `["<kind>","<instance>"]`',
            "An instance of another flag keeps the `driver_id` of that flag",
            "the list thus shows two entries with different identifiers: the refused one under "
            "`host.instance.<digest>`, and the instance that stays under its own `driver_id`.",
            "The flags of the Matter output are the one exception",
            "the declared instance takes precedence and the list shows one entry.",
        ):
            with self.subTest(statement=statement):
                self.assertIn(statement, visible)


if __name__ == "__main__":
    unittest.main()
