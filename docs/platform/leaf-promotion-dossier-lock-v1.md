Canonical source: this page.

# Leaf Promotion Dossier Lock V1

Initial issue: `Project-Helianthus/helianthus-docs-ebus#367` (`MSP-085`,
M8.5). Captured-runtime amendment:
`Project-Helianthus/helianthus-docs-ebus#393` (`MSP-085-LIVE-R1`).

Ordinary provenance dependencies are M7 gateway
`8bcba2107d10b149f984ac9546ea6427a9cda8a1`, M7 docs
`35d2eba256a77b6575a2b45c07e73f054ff74ced`, M8 gateway
`89cf8876a9cd8aa4e6aab9ad21cc05cac523426a`, and M8 docs
`9cede4c61a4f73019142b7418cf6f87537cf645c`. These source commits identify
the reviewed implementations. They are not authorization tokens and do not
cause execution or consumer exposure.

## Purpose And Boundary

This language-neutral contract locks promotion one exact semantic leaf at a
time. It consumes an M7 candidate identity and an M8 coexistence no-drift
proof, records the complete Leaf Promotion Dossier, and derives a deterministic
lock result. Protocol-specific eeBUS meaning, eBUS register meaning, runtime
APIs, GraphQL fields, Portal controls, Home Assistant entities, and command
payloads remain outside this contract.

Protocol source selectors remain opaque identity fields. Their meaning stays
with the protocol-owned documentation. This page owns only the cross-protocol
rules that determine whether one exact canonical semantic path is eligible for
later M9 consumer work.

M8.5 is not a family, device, or runtime approval. A result may validly contain
zero promoted leaves. That result is deterministic, successful validation, and
blocks all M9 consumer work until at least one leaf is promoted.

V1 has two closed profiles. `SYNTHETIC_CONFORMANCE` retains the four-state
offline fixture and cannot establish a live claim.
`DECLARED_FROM_SPECIFICATION` publishes the 18 heating values that the
specifications declare: it counts 18 promoted leaves, among them the
eeBUS-native ones. There is one unreleased V1: no V2, legacy alias, or
compatibility namespace exists.

The companion campaign profile `CAPTURED_RUNTIME_MULTI_LEAF_V1` in
[`captured-multi-leaf-promotion-v1.md`](./captured-multi-leaf-promotion-v1.md)
records the comparison with captured data as a verification level beside each
value: `VERIFIED_BY_CAPTURE`, `CAPTURE_MISMATCH`, or `NOT_RUN`. The level does
not condition publication. A mismatch stays visible and removes no published
value, and the four retired candidates keep their result.

## Canonical Machine Contract

The files in use are in `helianthus-docs-semantic`:

- [lock registry](https://github.com/Project-Helianthus/helianthus-docs-semantic/blob/main/acceptance/tools/promotion/internal/promotionlock/contracts/leaf-promotion-registry-v1.json);
- [dossier schema](https://github.com/Project-Helianthus/helianthus-docs-semantic/blob/main/acceptance/tools/promotion/internal/promotionlock/contracts/leaf-promotion-dossier-v1.schema.json);
- [private assessment schema](https://github.com/Project-Helianthus/helianthus-docs-semantic/blob/main/acceptance/tools/promotion/internal/promotionlock/contracts/leaf-promotion-captured-assessment-v1.schema.json);
- [lock result schema](https://github.com/Project-Helianthus/helianthus-docs-semantic/blob/main/acceptance/tools/promotion/internal/promotionlock/contracts/leaf-promotion-lock-result-v1.schema.json);
- [type names](https://github.com/Project-Helianthus/helianthus-docs-semantic/blob/main/acceptance/tools/promotion/internal/promotionlock/types.go),
  [builder](https://github.com/Project-Helianthus/helianthus-docs-semantic/blob/main/acceptance/tools/promotion/internal/promotionlock/build.go), and [verifier](https://github.com/Project-Helianthus/helianthus-docs-semantic/blob/main/acceptance/tools/promotion/internal/promotionlock/validation.go);
- positive fixtures: the
  [declared profile](https://github.com/Project-Helianthus/helianthus-docs-semantic/blob/main/acceptance/tools/promotion/internal/promotionlock/testdata/canonical/positive/captured-runtime-zero-profile.json),
  the [synthetic dossier](https://github.com/Project-Helianthus/helianthus-docs-semantic/blob/main/acceptance/tools/promotion/internal/promotionlock/testdata/canonical/positive/dossier.json), and
  the [synthetic result](https://github.com/Project-Helianthus/helianthus-docs-semantic/blob/main/acceptance/tools/promotion/internal/promotionlock/testdata/canonical/positive/result.json); and
- [capture registry](https://github.com/Project-Helianthus/helianthus-docs-semantic/blob/main/acceptance/tools/promotion/internal/promotioncapture/contracts/leaf-promotion-captured-multi-leaf-registry-v1.json),
  which declares the leaves.

The file name `captured-runtime-zero-profile.json` is older than its content.
It describes the profile `DECLARED_FROM_SPECIFICATION` with `total=18`,
`promoted=18`, `withheld=0`, `persisted_live_result=false`, and
`m9_consumer_gate=READY_FOR_M9`.

Unknown fields, duplicate JSON keys, malformed UTF-8, non-integer JSON
numbers, negative zero, and integers outside the portable JSON safe-integer
range are rejected. All object shapes and enum sets are closed. Optional
meaning uses explicit JSON `null`; omission is not another state.

The lock is the Go package `promotionlock`: `Build` derives the canonical
result of one profile, and `Verify` checks a result against the same inputs.
It reads no network, wall clock, locale, host identity, or unlisted evidence.

## Declared From Specification

The capture registry declares the leaves: every entry that is not retired has
the source status `SPECIFICATION_DECLARED_PUBLISHED`. The declared result has:

- `total=18`, `promoted=18`, `withheld=0`, and `dossier_count=0`;
- one assessment per leaf, with `decision=PROMOTED`, `terminal_state=null`, no
  withholding reason, and a retest trigger that names the two capture windows;
- `verdict=VALID_PROMOTION_LOCK` and `m9_consumer_gate=READY_FOR_M9`; and
- the export tier `PUBLIC_REDACTED`, without semantic paths or protocol
  identity.

The registry gives a promoted leaf the visibility `PUBLISHED`. The builder
still validates the M7 inputs, their public status, and the captured-runtime M8
evidence and report. These sources bind the result and never condition a
declared leaf. The bound public M7 projection contains 18 actual facts:
14 `RAW_ONLY` and four `WITHHELD`. A source fact that names a declared leaf
must carry the same fact hash.

The lock does not run the captured comparison, so its result carries no
verification level. The levels are recorded by the campaign that the
[captured multi-leaf page](./captured-multi-leaf-promotion-v1.md) describes.
The private assessment has `export_tier=PRIVATE_OPERATOR` and is not
persisted. A caller-authored status or report cannot substitute for the
derived one.

## One Dossier Per Leaf

The dossier form belongs to the `SYNTHETIC_CONFORMANCE` profile. The declared
profile creates no dossier.

Every leaf row carries all facts needed to decide that leaf. The exact
canonical semantic path is a rooted path, not a family prefix, device prefix,
or wildcard. The row also carries:

- one exact eBUS source identity;
- one exact opaque eeBUS entity/service/feature/path identity;
- one complete comparator;
- coexistence no-drift and rollback evidence;
- provenance and redacted hashes;
- replay regeneration bindings;
- one explicit retest trigger; and
- mutable proof when the leaf is mutable.

No row may rely on another row to fill missing identity or proof. The machine
form records `family=false`, `device=false`, and `sibling=false`. These booleans
normatively mean no family inheritance, no device inheritance, and
no sibling inheritance. A later family, device, or sibling observation creates a new
dossier; it cannot expand an existing lock.

## Exact Protocol Source Identity

The eBUS identity is selected from exactly one source family:

| Family | Required exact identity |
| --- | --- |
| B509 | target pseudonym and address, target product identity, register family and id, unit/scale source, and authoritative, mirror, or fallback role |
| B524 | target pseudonym, opcode, namespace, group, instance, register, target/source address context, group meaning, instance gate, register category, and unit/scale source |
| B555 | target pseudonym, device family, schedule/program identity, slot, day, time, operation-mode context, and unit/scale source |

B524 identity is opcode-first. `OP=0x02` and `OP=0x06` are separate namespaces.
The tuple `(opcode, group, instance, register)` is exact; the same group,
instance, and register under the other opcode is a different source. The
machine namespace `OP_0X02` must pair only with integer opcode `2`, and
`OP_0X06` must pair only with integer opcode `6`.

The eeBUS identity has exactly four opaque fields: entity, service, feature,
and path. Path is an ordered list of typed opaque selectors. The dossier does
not attach protocol meaning to those selectors and does not publish private or
vendor-restricted specification text.

## Comparator Lock

The comparator is immutable within one dossier hash. Every row requires:

- comparator type;
- bounded window and sample period;
- absolute and relative tolerance policy;
- unit conversion mode, units, scale, and offset;
- rounding mode and decimal places;
- minimum samples;
- maximum missing samples;
- stale cutoff;
- conflict threshold and consecutive-sample count;
- observed and missing sample counts; and
- one closed outcome.

The replay validator of this repository rejects reversed or empty windows,
missing samples above the declared maximum, observations below minimum samples
for a positive match, invalid identity conversions, and incoherent rounding.
Comparator changes are a retest trigger and produce a new dossier hash.

## Terminal Withheld States

`NO_SIGNAL`, `CLOUD_ONLY`, `CONFLICT`, and `NOT_TESTED` are terminal outcomes
for the evaluated dossier version. Every one maps only to:

```text
decision=WITHHELD
visibility=RAW_DEBUG_ONLY
```

Terminal rows remain reviewable as raw debug evidence. They are absent from
promoted semantics, stable registry projections, GraphQL, Portal, Home
Assistant, and command routing. A terminal row cannot be relabeled as promoted
without new evidence and a new dossier generated under its retest trigger.

A promoted row has `terminal_state=null`. The visibility of a promoted dossier
row is `Unknown`: the dossier schema lists `RAW_DEBUG_ONLY` and
`LOCKED_NOT_EXPOSED`, while the lock registry and the result schema give
`PUBLISHED`. No current artifact holds a promoted dossier row.

## Coexistence, Provenance, And Replay

Each row binds the exact M8 report id and hash, every scenario run id, every
protected-view hash, `no_drift=true`, and `rollback_exact=true`. A root source
binding pins the M7 graph/replay and M8 evidence/report identifiers and
redacted hashes. The V1 registry pins the source artifact files; the binding
and evidence class come from those files, not from a dossier's
self-description.

Leaf provenance lists exact source artifact ids, the ordered redacted input
hashes, and the normalized output hash. Raw identifiers, addresses outside the
closed identity shape, credentials, network coordinates, and unredacted
payloads are forbidden.

The declared public result also forbids semantic paths, eBUS addresses, eeBUS
entity/service/feature selectors, SKI, SHIP ID, `candidate_ref`, private-key
material, tokens, trust-store bytes, and vendor-restricted material. Commit
IDs, contract IDs, candidate IDs, and typed content hashes remain ordinary
public provenance. No private assessment is a stable MCP, GraphQL, registry,
or command API.

Replay regeneration hashes the semantic path, exact source identity,
comparator, decision, and terminal state. Expected and actual replay hashes
must match the normalized output hash. The dossier hash and result hash use
domain-separated canonical JSON. Replay is deterministic and offline.

Every row carries a retest trigger with trigger class, changed-input set, and
minimum new samples. Source artifact, identity, comparator, coexistence,
runtime, or lease changes invalidate the prior claim and require a new dossier.

## Mutable Leaf Safety

A mutable leaf requires a complete mutable-proof object even when its current
decision is withheld. The proof requires:

- an explicit lab whitelist entry and non-empty lease;
- one writer and a stable writer identity;
- the gateway/router write path only;
- direct adapter writes disabled;
- the complete closed set of abort conditions;
- rollback after every cycle; and
- exactly three independent perturbation cycles.

Each cycle has a unique cycle id, a distinct perturbation input hash, a
canonical UTC execution time inside the lease window, an observed-state hash,
a rollback-state hash, `independent=true`, and `rollback=EXACT`. Cycle times
are strictly increasing. The writer must abort on lease expiry, writer
conflict, loss of the gateway/router path, stale source evidence,
conflict-threshold breach, or rollback failure. Any abort or failed rollback
withholds the leaf and invalidates that cycle as promotion evidence.

Read-only leaves carry `mutable_proof=null`. A read lock never authorizes a
write.

## Evidence Eligibility

The specification declares support; a capture records a verification level. A
declared leaf needs no captured sample to be published. The declared profile
still requires its bound M8 source artifacts to carry
`CAPTURED_RUNTIME_EVIDENCE` and a `PASS` report. A synthetic graph or M8
artifact cannot take their place, and M8 no-drift by itself is not a promotion
claim.

The [synthetic result](https://github.com/Project-Helianthus/helianthus-docs-semantic/blob/main/acceptance/tools/promotion/internal/promotionlock/testdata/canonical/positive/result.json) with zero
promoted leaves is an example of the format only. It says nothing about the 18
published values. Its dossier records `SYNTHETIC_OFFLINE_FIXTURE`, `OFF_LAN`
(off-LAN), `profile=SYNTHETIC_CONFORMANCE`, and
`positive_promotion_claim=false`. It makes no positive promotion claim. Its
four leaves close the terminal-state matrix and produce:

```text
verdict=VALID_ZERO_PROMOTION
promoted=0
m9_consumer_gate=BLOCKED_ZERO_PROMOTED_LEAVES
```

This is a valid M8.5 result, not an error or empty-success shortcut. Its closed
consumer gate belongs to that synthetic result and does not block the declared
leaves. For this profile the builder accepts exactly the canonical synthetic
dossier and no captured input.

## Validation Precedence

The lock registry orders the failure categories:

1. `json.syntax`
2. `schema.dossier`
3. `limits.exceeded`
4. `registry.binding`
5. `identity.native`
6. `comparator.invalid`
7. `inheritance.forbidden`
8. `coexistence.invalid`
9. `provenance.binding`
10. `mutable.safety`
11. `mutable.rollback`
12. `state.terminal`
13. `evidence.ineligible`
14. `hash.replay`
15. `consumer.gate`
16. `hash.dossier`

Resource use is bounded before and after parse.

For the declared profile the registry orders `json.syntax`, `limits.exceeded`,
`registry.binding`, `captured.input`, `captured.predecessor`, the category of a
source validator, `captured.status`, `captured.coexistence`,
`captured.schema`, `assessment.ordering`, `assessment.derivation`,
`promotion.declared`, `consumer.gate`, `redaction.public`, `captured.result`,
and `hash.result`.

## M9 Handoff

M9 work is considered only for the exact leaves a valid lock result counts as
promoted: for the declared profile, the 18 semantic paths of the capture
registry. It cannot infer permission from a source family, device, sibling,
candidate bundle, M8 coexistence pass, or non-zero candidate count. A
zero-promoted-leaves result leaves every GraphQL, Portal, Home Assistant, and
command-routing task blocked. Publishing a value grants no command authority.

This amendment changes no runtime, transport, MCP, GraphQL, Portal, Home
Assistant, command, registry, B509, B524, or B555 behavior. It only defines
the language-neutral M8.5 assessment and public-redacted result contract.

## History: the older files in this repository

The files below belong to the older comparison of this repository. They carry
the same names as current files, so they are marked here as history. Their
hashes are part of the replay, so they are kept byte for byte.

| File in this repository | Note of history | In use |
| --- | --- | --- |
| `schemas/leaf-promotion-registry-v1.json` | Older registry. | [Lock registry](https://github.com/Project-Helianthus/helianthus-docs-semantic/blob/main/acceptance/tools/promotion/internal/promotionlock/contracts/leaf-promotion-registry-v1.json) |
| `schemas/leaf-promotion-dossier-v1.schema.json` | Same bytes as the current copy; this one serves the replay here. | [Dossier schema](https://github.com/Project-Helianthus/helianthus-docs-semantic/blob/main/acceptance/tools/promotion/internal/promotionlock/contracts/leaf-promotion-dossier-v1.schema.json) |
| `schemas/leaf-promotion-captured-assessment-v1.schema.json` | Older assessment schema. | [Assessment schema](https://github.com/Project-Helianthus/helianthus-docs-semantic/blob/main/acceptance/tools/promotion/internal/promotionlock/contracts/leaf-promotion-captured-assessment-v1.schema.json) |
| `schemas/leaf-promotion-lock-result-v1.schema.json` | Older result schema. | [Result schema](https://github.com/Project-Helianthus/helianthus-docs-semantic/blob/main/acceptance/tools/promotion/internal/promotionlock/contracts/leaf-promotion-lock-result-v1.schema.json) |
| `fixtures/leaf-promotion-dossier/v1/positive/dossier.json` | Older synthetic dossier. | [Synthetic dossier](https://github.com/Project-Helianthus/helianthus-docs-semantic/blob/main/acceptance/tools/promotion/internal/promotionlock/testdata/canonical/positive/dossier.json) |
| `fixtures/leaf-promotion-dossier/v1/positive/result.json` | Older synthetic result. | [Synthetic result](https://github.com/Project-Helianthus/helianthus-docs-semantic/blob/main/acceptance/tools/promotion/internal/promotionlock/testdata/canonical/positive/result.json) |
| `fixtures/leaf-promotion-dossier/v1/positive/captured-runtime-zero-profile.json` | Older profile fixture. | [Declared profile](https://github.com/Project-Helianthus/helianthus-docs-semantic/blob/main/acceptance/tools/promotion/internal/promotionlock/testdata/canonical/positive/captured-runtime-zero-profile.json) |
| `fixtures/leaf-promotion-dossier/v1/negative/` and `negative-captured/` | Vectors of the older validator. | No current counterpart. |
| `schemas/multi-runtime-coexistence-evidence-v1.schema.json` | M8 source of the older comparison. | [Evidence schema](https://github.com/Project-Helianthus/helianthus-docs-semantic/blob/main/acceptance/tools/promotion/internal/coexistence/contracts/multi-runtime-coexistence-evidence-v1.schema.json) |
| `schemas/multi-runtime-coexistence-registry-v1.json` | M8 source of the older comparison. | [Coexistence registry](https://github.com/Project-Helianthus/helianthus-docs-semantic/blob/main/acceptance/tools/promotion/internal/coexistence/contracts/multi-runtime-coexistence-registry-v1.json) |
| `fixtures/coexistence-no-drift/v1/positive/evidence.json` | Bound by the older dossier. | [Evidence fixture](https://github.com/Project-Helianthus/helianthus-docs-semantic/blob/main/acceptance/tools/promotion/internal/coexistence/testdata/canonical/positive/evidence.json) |
| `fixtures/coexistence-no-drift/v1/positive/report.json` | Bound by the older dossier. | [Report fixture](https://github.com/Project-Helianthus/helianthus-docs-semantic/blob/main/acceptance/tools/promotion/internal/coexistence/testdata/canonical/positive/report.json) |
| `fixtures/synchronized-evidence/v1/negative/bundle-hash-mismatch.json` | Older vector. | [Vector](https://github.com/Project-Helianthus/helianthus-docs-semantic/blob/main/acceptance/tools/promotion/internal/syncevidence/testdata/canonical/negative/bundle-hash-mismatch.json) |

The replay is run by
[`validate_leaf_promotion_dossier.py`](https://github.com/Project-Helianthus/helianthus-docs/blob/main/scripts/validate_leaf_promotion_dossier.py)
against the files in this repository. Its failure categories, its
`verify`, `replay`, and `derive-captured` commands, and its results describe
those files only.
