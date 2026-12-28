# MCP Endpoint

The gateway serves MCP at `/mcp`. The server presents itself as
`helianthus-gateway`. Its tools belong to no single protocol:

| Tools | Use |
| --- | --- |
| [`driver_`](#driver-namespaces) | Read the native values of a driver and call its methods |
| [`semantic_v1_`](#semantic-reads) | Read SemReg: resources, relations, lenses, the catalog and the detail of an asset |
| [`helianthus_runtime_`](#g5-runtime-lifecycle-mcp-contract-d4) | List, start, stop and restart drivers, and read the state of the gateway |

GraphQL serves the same members under the same keys; see [graphql.md](graphql.md).

## Current Status

Until the Helianthus 1.0 release, all MCP namespaces are pre-stable; a version in
a tool name is not a stability promise. A contract version declared by an
individual surface, such as `1.0`, does not end this period. Schema or behaviour
may change with updated goldens, documentation, and a note in the pull request.
A renamed or removed tool is an unknown tool: there is no alias.

The tool `helianthus_runtime_status_get` takes no arguments. Its `data` has
`daemon_status` for the gateway process and `adapter_status` for its adapter link,
each with `status`, `firmware_version`, `updates_available` and, when known,
`initiator_address`.

A JSON-RPC request that names a member twice is refused, also when the two names
differ only in upper and lower case.

### Shared request and envelope rules

Every tool answers with one envelope:

| Member | Content |
| --- | --- |
| `meta.contract` | `name`, `major` and `minor` |
| `meta.consistency` | `mode`: `LIVE`, or `EVALUATED_SEMREG_PUBLICATION` for the snapshot read |
| `meta.data_timestamp` | The time of the answer |
| `meta.data_hash` | The SHA-256 of `data` |
| `data` | The result. Refusals carry `null` except for a lifecycle mutation refused with `REVISION_CONFLICT`. Its `data` contains only the current `desired_state` and `desired_revision`. |
| `error` | Null, or `code`, `message`, `retriable` and `source_layer` |

The tool result of a refused call is marked as an error.

For example, `data` can be `{"desired_state": "RUNNING", "desired_revision": "8"}`
when `error.code` is `REVISION_CONFLICT`.

## G5 runtime lifecycle MCP contract (D4)

This is the first external control contract for
[docs issue #717](https://github.com/Project-Helianthus/helianthus-docs-ebus/issues/717),
a partial slice of [gateway #1032](https://github.com/Project-Helianthus/helianthus-gateway/issues/1032).
The five runtime tools are **implemented** and included in the implemented
inventory below. The gateway always lists them while it runs and they answer
`UNAVAILABLE` when no service is composed. Registration is owned by
[gateway runtime control](https://github.com/Project-Helianthus/helianthus-gateway/blob/main/mcp/runtime_control.go)
and composed by the
[HTTP server](https://github.com/Project-Helianthus/helianthus-gateway/blob/main/cmd/gateway/gateway_http_server.go). A5's internal service for
`ebus.primary` is implemented by the merged
[gateway PR #1241](https://github.com/Project-Helianthus/helianthus-gateway/pull/1241).
That software status establishes neither hardware validation nor a universal
provider SPI. The [lifecycle contract](../architecture/runtime-driver-lifecycle.md)
owns durable decisions, refusal order and CTL/LIFE semantics.

### Ordinary discovery and dispatch

The exact tool family is `helianthus_runtime_{list,get,start,stop,restart}`.
All five tools must appear in ordinary `tools/list` and dispatch through
every ordinary MCP transport the gateway offers (HTTP today), including with
eeBUS disabled or absent.
Registration lasts for the shell's lifetime, independently of driver startup,
STOPPED/FAILED state and eeBUS provider availability. A disabled driver remains
visible; tool disappearance is not an unavailable-state signal.

Final D4 requires no lifecycle principal checks, authority adapter or
authorization before 0.9. No owner-only kernel socket, separate listener,
operator-boundary-only registration or eeBUS dependency is introduced. Existing
native-write checks and unrelated eeBUS security boundaries keep their current
owners. These are host tools; a driver contributes its own members through its
[namespace](#driver-namespaces). Every namespace remains pre-stable until 1.0. Intentional
changes require documentation, deterministic envelopes, schema/output goldens
and PR explanation; neither a compatibility veto nor promotion to a new major
or experimental namespace applies before 1.0.

### Closed inputs and exact service delegation

The MCP adapter is a thin `ControlService` delegate. The companion's conceptual
`ListDrivers`/`GetDriver`/`StartDriver`/`StopDriver`/`RestartDriver` operations map
to the landed internal `Service` methods as follows:

| Wire tool | Complete arguments object | Internal service call |
|---|---|---|
| `helianthus_runtime_list` | `{}` | `List()` |
| `helianthus_runtime_get` | `{"DriverID":"ebus.primary"}` | `Get(DriverID)` |
| `helianthus_runtime_start` | `{"DriverID":"ebus.primary","ExpectedRevision":"7"}` | `Decide(ctx, MethodStart, request)` |
| `helianthus_runtime_stop` | `{"DriverID":"ebus.primary","ExpectedRevision":"7"}` | `Decide(ctx, MethodStop, request)` |
| `helianthus_runtime_restart` | `{"DriverID":"ebus.primary","ExpectedRevision":"7"}` | `Decide(ctx, MethodRestart, request)` |

These are closed, case-sensitive objects: reject missing, additional or duplicate
members, non-object inputs and non-string values with
`INVALID_ARGUMENT`. Detect duplicates before decoding can discard them. List
has no members; get has exactly `DriverID`; each mutation has exactly the two
shown members. No idempotency key, request digest, receipt, principal, authority,
operation handle or caller-selected deadline member is accepted or returned.
This removes lifecycle command tracking entirely; `meta.data_hash` and internal
semantic replay digests retain their separate purposes.
A request body with trailing data is rejected at the transport as an invalid
request before any tool runs; `arguments` cannot carry trailing data.

`DriverID` matches `^[a-z][a-z0-9]*(?:[.-][a-z0-9]+)*$`, at most 128 bytes,
and must identify a registered driver. A noncanonical or unregistered ID is
`NOT_FOUND`, without construction or endpoint access. `ExpectedRevision` echoes
the read-back `desired_revision`, never the catalog/view revision: a canonical
nonzero unsigned 64-bit decimal JSON string. Reject `"0"`, `"01"`, signs,
whitespace, numbers and overflow. Response revisions are canonical unsigned
64-bit decimal strings and may be `"0"` only for a withheld/unissued view.

Every call uses a finite context deadline. The transport adapter supplies a
bounded deadline when the transport has none and preserves an earlier caller
deadline; this adds no argument field. Mutations retain the service's fixed
refusal order, bounded namespace-wide serialization wait, deadline recheck
after acquiring it and pre-commit recheck. Neither same-desired requests nor
retries renew operation budgets. The adapter must not call DriverManager,
construct a provider, open an endpoint, reconcile or poll in place of the service.

### Read and mutation data

List `data` has exactly `catalog_revision` and `drivers`. Get `data` has exactly
`catalog_revision` and `driver`. Each driver object projects the landed cached
`DriverStatus` with exactly these fields; every member except the optional
`recovery` and `failure` is always present:

| Wire field | Internal field / meaning |
|---|---|
| `driver_id` | `DriverID`, canonical configured identity |
| `enabled` | `Enabled`, configuration eligibility |
| `desired_state` | `DesiredState`, `RUNNING` or `STOPPED` |
| `desired_revision` | `DesiredRevision`, durable optimistic revision string |
| `observed_state` | `ObservedState`, `DISABLED`, `STOPPED`, `STARTING`, `RUNNING`, `DEGRADED`, `BACKOFF`, `STOPPING` or `FAILED` |
| `reason` | `Reason`, categorical manager reason string, never a raw error |
| `safety_quarantined` | `SafetyQuarantined`, unproven native close |
| `revision` | `Revision`, catalog/view revision string |
| `recovery` | Optional recovery schedule, present only while `observed_state` is `BACKOFF`; defined below |
| `failure` | Optional cause of a failed driver, present only while `observed_state` is `FAILED`; defined below |

The driver object stays closed except for two optional members, `recovery` and
`failure`. `recovery`
is present only while `observed_state` is `BACKOFF`. In `DISABLED`, `STOPPED`,
`STARTING`, `RUNNING`, `DEGRADED`, `STOPPING` and `FAILED` it is absent: never
`null`, never an empty object. `RETRY_SCHEDULED` is a `reason` value that
`BACKOFF` reports, not an observed state, so a reason alone never admits the
member. A driver in `BACKOFF` may omit it; absence there means only that no
schedule is published. Reads still perform no endpoint I/O: the member reports
the cached schedule.

When present, `recovery` is a closed object with exactly these four members, all
required:

| `recovery` member | Type and meaning |
|---|---|
| `attempt` | Integer of at least 1: the one-based number of the recovery attempt scheduled for `next_attempt_at` |
| `next_attempt_at` | String: when that attempt is due, an RFC 3339 UTC timestamp written with the `Z` designator, whole seconds or up to nine fractional digits, never a numeric offset |
| `last_failure_class` | String: one of `DIAL_FAILED`, `TIMEOUT`, `TRANSPORT_CLOSED` or `OTHER` |
| `last_failure_cause` | String: display text of the last failure, 0 to 160 characters, printable ASCII (U+0020 to U+007E), with every address stripped by the gateway |

This contract names no failure class for a driver attempt: its closed reason
codes describe the driver state, not the attempt that failed. `last_failure_class`
therefore has the following closed set, and adding a value is a contract change:

| `last_failure_class` | Meaning |
|---|---|
| `DIAL_FAILED` | The transport connection could not be established |
| `TIMEOUT` | The attempt, or an established transport, exceeded its time limit |
| `TRANSPORT_CLOSED` | An established transport was closed or lost |
| `OTHER` | Any other retryable failure |

`next_attempt_at` is a scheduled time, not a promise that the attempt starts at
that instant. The gateway removes every address from `last_failure_cause` before
publishing it: no IP address, host name, port, URL, device path or hardware
address remains. Consumers display the text and do not parse it; the
machine-readable member is `last_failure_class`. Accepted-mutation data and
`REVISION_CONFLICT` data are unchanged and never carry `recovery`; the member
adds no tool, argument, error code or GraphQL field.

Compatibility: `recovery` is an additive, optional member, a change of the kind a
minor revision would admit. Responses for drivers outside `BACKOFF` are
unchanged, so a consumer written against the closed driver object without
`recovery` keeps working for them. A consumer that rejects unknown driver members
must accept `recovery` before it reads from a gateway that publishes it. The
pre-1.0 rule above governs: this change is recorded by this documentation, the
updated examples and the pull request, and `meta.contract` stays `major: 1`,
`minor: 0`.

`failure` reports why a driver is in `FAILED`, and is present only while
`observed_state` is `FAILED`. In `DISABLED`, `STOPPED`, `STARTING`, `RUNNING`,
`DEGRADED`, `BACKOFF` and `STOPPING` it is absent: never `null`, never an empty
object. A driver in `FAILED` may omit it: a gateway that has no detail leaves it
out. Reads still perform no endpoint I/O: the member reports cached detail.

When present, `failure` is a closed object with exactly two members, both
required. `class` is a string from the closed `last_failure_class` set above,
with the meanings in its table. `cause` is a string of display text under every
rule stated above for `last_failure_cause`: its length, its character range and
the removal of every address by the gateway. Consumers display `cause` and do not
parse it; the machine-readable member is `class`. Accepted-mutation data and
`REVISION_CONFLICT` data never carry `failure`; the member adds no tool,
argument, error code or GraphQL field.

The `OTHER` row above is worded for a retryable failure. Whether `OTHER` also
names a `FAILED` cause that is not retryable is **Unknown**.

`failure` follows the compatibility rule of `recovery`: it is an additive,
optional member, and `meta.contract` stays `major: 1`, `minor: 0`. Its addition
changes only responses for drivers in `FAILED`. A consumer that rejects unknown
driver members must accept `failure` before it reads from a gateway that
publishes it.

The examples below show one `BACKOFF` driver with `recovery`, one `RUNNING`
driver with neither optional member and one `FAILED` driver with `failure`. The
committed checker rejects `recovery` in every state but `BACKOFF`, `failure` in
every state but `FAILED`, any other driver member, and a `recovery` or `failure`
object with a missing, extra, out-of-range or malformed member. Gateway output
goldens must cover the same cases.

List includes every registered driver, sorted bytewise by `driver_id`, with
`drivers: []` for an empty catalog. Entries and `catalog_revision` come from
one coherent cached service read; every entry's `revision` equals that catalog
revision. Get uses its one cached entry's revision as `catalog_revision`.
Do not assemble a list with repeated get calls. Reads perform no endpoint I/O
and remain responsive while another driver is starting, stopping or blocked in
persistence. Internal event cursors and typed work slots are not public fields.
These G5 shapes supersede the older proposed `drivers.v1.*` inventory and richer
`DriverSnapshotV1` projection in [driver-runtime-v1.md](./driver-runtime-v1.md)
for this first external slice; that older proposal must not create extra tools,
fixed placeholder drivers or invented observations in PR 2.

The list/get data shapes above describe successful reads with validated durable
revision bounds. If either the issued-revision high-water mark or durable catalog
revision is missing with existing control material, malformed, unreadable,
unsupported or overflowing, both `helianthus_runtime_list` and
`helianthus_runtime_get` refuse with `UNAVAILABLE` and `data: null`. Return no
driver snapshot, success catalog or usable revision; never substitute zero,
a sentinel, stale cached state or corrupt values, even if the other bound is
valid. With both counters valid and coherent cached records, one or all drivers
may be `FAILED` while reads retain the ordinary sorted, coherent projection.

A zero-valued catalog revision always refuses, including for an empty registry.
With existing control material that includes a registered driver, a zero-valued
issued mark also refuses. Both use the same non-retriable read envelope with
the categorical message `Durable control state unavailable; offline repair required`.
These zero values cannot supply revision authority even when the other counter
is valid. An empty registry in which nothing was ever decided may retain issued
mark 0, but its catalog revision must still start at 1. Preserve the record under
the load rules; no bootstrap seed follows.

The issued mark must also bound every desired revision in the verified retained
D5 recovery stream. If any such revision exceeds the mark, or the retained D5
stream cannot be verified, the shared issued bound is unvalidated even when
all current records are at or below it. After the existing get identity checks,
every registered get and the entire list return non-retriable `UNAVAILABLE`
with `data: null` and no usable revision. Preserve the mark, records and D5
material; do not advance the mark, discard recovery evidence or bootstrap to
make reads succeed.

For get, the existing driver-ID input checks and registry-membership refusal are decided first, because they need no durable state: a noncanonical or unregistered `DriverID` returns `NOT_FOUND`, without construction or endpoint access; only a canonical, registered driver ID proceeds to the durable-bounds check and its `UNAVAILABLE` refusal; list has no driver ID.

With both shared counters valid, a registered driver whose existing durable
record has a missing or malformed `desired_revision` has no authoritative read
revision. After the existing get identity checks, get of that driver and the
entire list refuse with `UNAVAILABLE` and `data: null`, using the same
non-retriable read envelope as invalid shared bounds. Do not omit the driver,
substitute the current mark, or use stale cached fields. Get of an independent
driver with a validated coherent record remains usable. The current-mark
fallback applies only when the driver's record is absent, never when an
existing record is malformed; preserve that record under the load rules.

The same refusal applies when both shared counters and `desired_revision`
are valid but the existing registered record has a missing or invalid
`desired_state` (a present value other than exactly `RUNNING` or `STOPPED`).
After the existing get identity checks, the affected get and the entire list
return `UNAVAILABLE` with `data: null` and no usable revision in the same
non-retriable read envelope. An independent valid get remains usable. Preserve
the record under the load rules; no current-mark fallback, invented intent or
omission of the driver is allowed.

With both shared counters individually valid, an existing registered record
must satisfy `0 < desired_revision <= issued mark`. A canonical zero revision
or a revision above the issued mark is incoherent and receives the same refusal:
after the existing get identity checks, the affected get and the entire list
return non-retriable `UNAVAILABLE` with `data: null` and no usable revision.
An independent get with a coherent record remains usable. Preserve the record;
never substitute the mark, omit the driver, clamp the revision or advance the
mark to make the read succeed. For example, with issued mark `7`, record
revisions `0` and `8` refuse; distinct revisions `6` and `7` satisfy this bound.
The catalog revision is a separate view counter, never a desired-revision bound.

Existing registered records must also have distinct desired revisions across
drivers. If two records share a revision, both affected gets and the entire
list return non-retriable `UNAVAILABLE` with `data: null` and no usable revision
after the existing get identity checks; an independent get with a coherent,
noncolliding record remains usable. For example, two registered records at
revision `6` under issued mark `7` both refuse. Preserve both records; do not
choose a winner, renumber either record or use the absent-record mark fallback.
This uniqueness check applies to stored record revisions, not the current-mark
projection for an absent record.

For invalid shared bounds, unverified retained D5 material, or missing, malformed
or incoherent durable record fields (including revision collisions), use
the categorical message `Durable control state unavailable; offline repair required`.

Synthetic list `data` example (not a live observation):

```json
{
  "catalog_revision": "29",
  "drivers": [
    {
      "driver_id": "ebus.primary",
      "enabled": true,
      "desired_state": "RUNNING",
      "desired_revision": "7",
      "observed_state": "BACKOFF",
      "reason": "RETRY_SCHEDULED",
      "safety_quarantined": false,
      "revision": "29",
      "recovery": {
        "attempt": 3,
        "next_attempt_at": "2000-01-01T00:00:08Z",
        "last_failure_class": "DIAL_FAILED",
        "last_failure_cause": "dial: connection refused"
      }
    }
  ]
}
```

Synthetic get `data` example for the same driver after it recovered (not a live
observation):

```json
{
  "catalog_revision": "30",
  "driver": {
    "driver_id": "ebus.primary",
    "enabled": true,
    "desired_state": "RUNNING",
    "desired_revision": "7",
    "observed_state": "RUNNING",
    "reason": "NONE",
    "safety_quarantined": false,
    "revision": "30"
  }
}
```

Synthetic get `data` example for a driver in `FAILED` (not a live observation):

```json
{
  "catalog_revision": "31",
  "driver": {
    "driver_id": "ebus.primary",
    "enabled": true,
    "desired_state": "RUNNING",
    "desired_revision": "7",
    "observed_state": "FAILED",
    "reason": "PROVIDER_UNAVAILABLE",
    "safety_quarantined": false,
    "revision": "31",
    "failure": {
      "class": "DIAL_FAILED",
      "cause": "dial: connection refused"
    }
  }
}
```

Accepted mutations and same-desired no-ops return only this `data` shape:

```json
{"desired_state":"RUNNING","desired_revision":"8"}
```

Acceptance acknowledges durable intent, not native completion. Observe progress
and failure through list/get. START while desired RUNNING and STOP while desired
STOPPED are no-ops only after the revision comparison: they change no revision,
retry budget, observation or quarantine. RESTART requires desired RUNNING,
keeps it RUNNING and accepts a new replacement/revision each time. After a lost
RESTART response, read back before retrying: an old-revision retry conflicts;
a fresh-revision retry after settlement performs **another restart**. Readback
does not attribute completion to a particular call. No completed-call lookup
or replay result exists.

### Envelope, lifecycle errors and acceptance vectors

All five tools use the existing `meta`, `data`, `error` envelope, including
`meta.contract` (`name: helianthus-ebus-mcp`, `major: 1`, `minor: 0`),
`meta.consistency` (`mode: LIVE`), `meta.data_timestamp` and `meta.data_hash`.
Lifecycle tools accept no snapshot/consistency argument and do not read an eBUS
snapshot. `data_timestamp` is UTC RFC3339Nano response metadata, not a native
capture time. `data_hash` is the existing lowercase SHA-256 of the JSON-marshaled
`data` alone: stable member encoding and sorted lists produce the same hash for
the same data even when response metadata changes. Compute hashes in goldens;
do not make a literal digest a contract field. Success has `error: null`.

Refusals set MCP `isError: true` and use the existing error object members
`code`, `message`, `retriable`, `source_layer` (`gateway`). Messages are bounded,
categorical and sanitized. Normally `data` is null; `REVISION_CONFLICT` carries
only the current cached `{desired_state, desired_revision}` view, matching the
landed service refusal, without an observed completion claim. Preserve these
lifecycle codes rather than collapsing them into generic transport errors:

| Code | Meaning / retry |
|---|---|
| `INVALID_ARGUMENT` | Closed-shape/revision error or no finite service deadline; correct the call |
| `NOT_FOUND` | Noncanonical or unregistered ID; no effects |
| `FAILED_PRECONDITION` | Disabled configuration, unusable control, RESTART while STOPPED, quarantine or unresolved recovery; resolve the precondition |
| `UNAVAILABLE` | Persistence failure or pending ambiguous readback; retry only after resolution/readback |
| `DEADLINE_EXCEEDED` | Deadline expired before decision; use a new deadline and read back if delivery was uncertain |
| `REVISION_CONFLICT` | Stale desired revision; read back before deciding again |
| `TRANSITION_BUSY` | Typed slot full or namespace decision wait exceeded; bounded retry, no revision-comparison outcome implied |
| `RESOURCE_EXHAUSTED` | Bounded storage/reservation cannot fit; retry after capacity is available |
| `COUNTER_EXHAUSTED` | Required unsigned counter cannot advance; no wrap or retry loop |

For list/get, the `UNAVAILABLE` row also covers invalid or unvalidatable durable
revision bounds (including the retained D5 cross-check) and incoherent or colliding record revisions: set `isError: true`, `data: null` and `retriable: false`, using
the existing categorical error members and envelope. Hash JSON null as usual;
metadata must not imply a validated lifecycle revision. Explicit GUID-preserving
offline repair is required; retry, restart, provider recovery and configuration
reload cannot repair the bounds. Keep the shell and tools available. The ordered
refusal table still governs mutations, where unusable control remains
`FAILED_PRECONDITION`; the read error grants no online repair or bypass of the
offline reset's own requirement for validated bounds.

Synthetic failure envelopes below use a deterministic synthetic clock and hash the JSON text `null`; neither metadata value is revision authority. Missing, malformed, unreadable, unsupported and overflowing bounds, retained D5 verification failures or revisions above the mark, and incoherent or colliding record revisions, use the same categorical envelope without exposing the invalid value. The get label identifies the manager registry read, not a new tool. The outer MCP tool result must set `isError: true`; the payload envelopes below contain exactly `meta`, `data`, and `error`.

The `data_hash` values are publication placeholders, not wire values. Validation requires `<computed-data-hash>` and replaces it in memory with the lowercase SHA-256 digest of the JSON text `null`; no concrete digest is published.

Synthetic list failure with an invalid issued bound:

```json
{
  "meta": {
    "contract": {
      "name": "helianthus-ebus-mcp",
      "major": 1,
      "minor": 0
    },
    "consistency": {
      "mode": "LIVE"
    },
    "data_timestamp": "2000-01-01T00:00:00Z",
    "data_hash": "<computed-data-hash>"
  },
  "data": null,
  "error": {
    "code": "UNAVAILABLE",
    "message": "Durable control state unavailable; offline repair required",
    "retriable": false,
    "source_layer": "gateway"
  }
}
```

Synthetic get of `ebus.primary` failure with an invalid catalog revision:

```json
{
  "meta": {
    "contract": {
      "name": "helianthus-ebus-mcp",
      "major": 1,
      "minor": 0
    },
    "consistency": {
      "mode": "LIVE"
    },
    "data_timestamp": "2000-01-01T00:00:00Z",
    "data_hash": "<computed-data-hash>"
  },
  "data": null,
  "error": {
    "code": "UNAVAILABLE",
    "message": "Durable control state unavailable; offline repair required",
    "retriable": false,
    "source_layer": "gateway"
  }
}
```

The [ordered lifecycle refusal table](../architecture/runtime-driver-lifecycle.md#validate-decide-and-commit)
is authoritative when several checks fail. `CLOSE_UNCONFIRMED` is an observed
reason, not a request error. Semantic `ErrorID` values remain unchanged in their
own domain. No lifecycle GraphQL field, resolver, mutation or subscription is
introduced; existing eBUS MCP/GraphQL status parity remains required.

PR 2 must supply deterministic schema/output goldens and synthetic
discovery/dispatch over every ordinary MCP transport the gateway offers (HTTP
today) with eeBUS disabled; verify exact closed fields, duplicate member refusal,
transport-level rejection of trailing data, sorted coherent reads and every
error mapping.
Apply amended CTL-01/02 (reads), CTL-03/05/14/15/19 (validation, refusal order and
deadlines), CTL-04/06/10/11 (no-op and lost responses), CTL-07/08/09 (serialized
replacement/recovery), CTL-12/13/16 (revision/durability) and CTL-17/18
(bootstrap/disabled configuration). Preserve A2 LIFE close-before-replacement
and late-result fences. This page supplies documentation acceptance only;
transport execution, smoke tests and hardware qualification remain unverified.

## Driver namespaces

Each driver serves its own elements in a namespace: devices, values, methods and
the state of its transport. The generic `driver_` tools reach all of them, so a new
value or method of a driver needs no new tool. The code is
[`mcp/driver_members.go`](https://github.com/Project-Helianthus/helianthus-gateway/blob/main/mcp/driver_members.go).

| Tool | Arguments | Result `data` |
| --- | --- | --- |
| `driver_namespaces_list` | none | `cut`, `root` and `namespaces`, each with `owner`, `namespace` and all its `instances` |
| `driver_members_list` | `namespace`, `instance`, `node`, `page_size`; optional `kind`, `page_token`, `cut` | `cut`, `members` and, while more remain, `next` |
| `driver_member_get` | `key`; optional `cut` | `descriptor` and `value` |
| `driver_method_call` | native: `key`, optional `input`; semantic: `method` and `request`; optional `cut` | native: `native` or `error`; semantic: the operation result |

`key` is one object with `namespace`, `instance`, `node` and `local`. GraphQL uses
the same key.

### Finding a member

1. `driver_namespaces_list` names every namespace with its instances. An instance
   without members is listed too.
2. Call `driver_members_list` with the namespace, the instance and `root` as
   `node`.
3. An entry of kind `node` carries its own `node`. Call `driver_members_list` with
   it to go one level down. An entry of kind `attribute` or `method` carries its
   `key`.
4. Repeat a call with `cut` and with `next` as `page_token` for the next page. A page
   can hold fewer entries than `page_size`, or none, while `next` is set.

`kind` filters the entries: `node`, `attribute`, `method` or `view`. A page token of
another cut is refused with `revision_conflict`. An instance that is not declared is
`dangling_reference`. Listing starts no request on a bus.

### Reading a value

`driver_member_get` returns what the driver holds; it starts no request on a bus.
The driver decides what is read and how often.

| Member of `value` | Meaning |
| --- | --- |
| `Status` | `current`, `stale` or `absent` for a value that belongs to the cut; `live_only`, `changed` or `unavailable` otherwise |
| `Encoded` | The value, base64 of the encoding that the schema of the member states |
| `Raw` | The native bytes, when the driver holds them |
| `Unit` | The native unit, when it is declared |
| `Verification` | How far the value is confirmed, as the driver states it |
| `ReceivedAt`, `Age`, `Freshness` | When the value was received, its age in nanoseconds and its freshness |
| `Pinned` | True when the value belongs to the cut |

A cut holds a native value only when the driver reports a revision with it. Without
a revision each read asks the driver again, so two reads can come from different
polling cycles.

### Calling a method

`input` is base64 of the argument that the method declares. The eBUS methods take
one JSON object and return one JSON object. `native` is base64 of the result. A
method that refuses or fails says so in its result; `error` says that the call
itself failed.

For a semantic operation, give the tree key of the operation as `method` and the
SemReg operation request as `request`. The request then goes to the owner of the
setting, as on the [operation route](semantic-operation-route.md).

### The namespaces

| Namespace | Driver | Where its members are described |
| --- | --- | --- |
| `ebusreg` | eBUS | [Values](graphql.md#records-of-the-ebus-view) and [methods](#methods-of-the-ebus-driver) |
| `modbusreg` | Modbus | [helianthus-docs-modbus](https://github.com/Project-Helianthus/helianthus-docs-modbus) |
| `canbusreg` | CAN | [helianthus-docs-canbus](https://github.com/Project-Helianthus/helianthus-docs-canbus) |
| `eebusreg` | eeBUS | [helianthus-docs-eebus](https://github.com/Project-Helianthus/helianthus-docs-eebus) |

The host reserves one namespace for each driver kind, under the name of the kind.
A build with the [Matter output](../architecture/northbound-output-hook.md#matter)
also has `matter`. The answer of `driver_namespaces_list` is the complete list.

### Values of the eBUS driver

The gateway configures one instance of `ebusreg` with the key `primary`. Its values
are attributes of the instance node with the local names `query.<field>`:

`query.zones`, `query.dhw`, `query.circuits`, `query.radio_devices`,
`query.fm5_semantic_mode`, `query.fm5_interpretation`, `query.solar`,
`query.cylinders`, `query.energy_totals`, `query.boiler_status`, `query.system`,
`query.schedules`, `query.adapter_hardware_info`,
`query.vaillant_regulator_capability`, `query.legacy_controller`,
`query.bus_identification_evidence`, `query.bus_messages`, `query.bus_periodicity`,
`query.bus_summary`, `query.devices`, `query.device`, `query.bus_protocol_specimens`
and `query.watch_summary`.

For `query.device`, decode `value.Encoded` as a JSON object with one record per
address. The corresponding GraphQL `device(address:)` returns one device or
`null` for an unknown address.

Each member of a record is an attribute too, for example
`zone_state.zone_room_temperature`. Such an attribute is readable while exactly one
record holds it; with two zones, read `query.zones`. The
[record tables](graphql.md#records-of-the-ebus-view) list every field with its unit.
None of these values reports a revision, so `Pinned` is false.

The registers of a device are values of its own node, with raw bytes and native
unit; see [registers and catalogue values](graphql.md#registers-and-catalogue-values).

### Methods of the eBUS driver

The methods belong to the instance node. The argument is one JSON object.

| Method | Arguments | Use |
| --- | --- | --- |
| `invoke` | `address`, `plane`, `method`, `intent`, `allow_dangerous`; optional `params`, `idempotency_key`, `timeout_ms` | Call one method of one device |
| `set_system_config`, `set_boiler_config` | `field`, `value` | Write one [setting](#accepted-system-zone-and-boiler-setter-keys) |
| `set_circuit_config`, `set_zone_config` | `index`, `field`, `value` | Write one setting of a circuit or zone |
| `set_zone_time_program` | `kind` (`heating` or `cooling`), `zone`, `weekday`, `slots` | Write one day of a zone program |
| `set_dhw_time_program`, `set_circulation_time_program`, `set_silent_time_program` | `weekday`, `slots` | Write one day of another program |
| `standard_services` | none | List the standard services |
| `standard_commands` | optional `pb` | List the standard commands |
| `standard_command` | `id` | Describe one command |
| `standard_decode` | `pb`, `sb`, `payload_hex`, `direction`, `frame_type` | Decode one standard message |
| `standard_responder_capability` | none | Read the responder capability of the transport |
| `vaillant_capabilities`, `vaillant_errors`, `vaillant_service_current`, `vaillant_live_monitor_session` | optional `target_address` | Service state of a device |
| `vaillant_error_history`, `vaillant_service_history` | optional `target_address`, `index` | One history entry |
| `vaillant_errors_history` | optional `target_address`, `limit` | The error history |
| `vaillant_live_monitor` | `action`; optional `target_address`, `issuer_token` | Live-monitor session |
| `explorer_scan_start`, `explorer_scan_status`, `explorer_scan_results`, `explorer_scan_cancel` | scan ranges; `offset` and `limit` for the results | Register scan |
| `explorer_read` | `kind`, `target` and the selector | Read one register |
| `explorer_identification`, `devices_without_profile`, `record_device` | see the descriptor of the method | Identify and record a device |

`slots` is JSON text: a list of objects with `start_hour`, `start_minute`,
`end_hour`, `end_minute` and, for a zone, `temperature_c`.

`invoke` needs an explicit `intent` and a boolean `allow_dangerous`. `READ_ONLY`
accepts only a known method that is classified as read-only. `MUTATE` needs
`allow_dangerous: true` and a non-empty `idempotency_key`.

The driver keeps a key while its call runs and for 30 seconds after the call
succeeded. In that time the same change under the same key returns the earlier
result without a second request on the bus, and another change under that key is
refused with `CONFLICT`. After that time the key is free: the same call writes to
the bus again. A call that fails, also with `TIMEOUT`, frees its key at once, although
its request may have reached the device.

The keys are in the memory of the running driver instance only. A restart of the
instance or of the gateway frees every key, also within the 30 seconds: the same call
then writes to the bus again. A key therefore does not protect a late retry or a retry
after a restart. When a response is lost, read the setting before you send the change
again.

The event streams `broadcast`, `zone_update`, `dhw_update`, `energy_update`,
`boiler_status_update`, `radio_devices_update` and `explorer_scan_progress` are
served by GraphQL only; see
[subscriptions](graphql.md#subscriptions).

## Semantic reads

| Tool | Read | Page |
| --- | --- | --- |
| `semantic_v1_resources_list` | The resources of the installation | [Semantic graph read](semantic-graph-read.md) |
| `semantic_v1_traverse` | The relations from an entry point | [Semantic graph read](semantic-graph-read.md) |
| `semantic_v1_lens_get` | The content of a lens | [Semantic graph read](semantic-graph-read.md) |
| `semantic_v1_catalog_get` | The element catalog | [Semantic graph read](semantic-graph-read.md) |
| `semantic_v1_snapshot_get` | The detail of selected assets | [Snapshot read](semantic-snapshot-read.md) |

They answer with the same canonical record as the GraphQL fields. Their values are
in SI units and come from every driver.

## Bus observation values of the eBUS driver

These values describe the bus and the transport, not the heating system. They are
kept in bounded stores of the driver. The state of the passive path, its warm-up
and the timing quality stay visible in `status` also while old records are still
listed: a list that is not empty does not prove that the passive path works now.
The complete field lists are in the
[record tables](graphql.md#records-of-the-ebus-view).

### `query.bus_summary`

The current state of bus observation.

| Field | Type | Meaning |
| --- | --- | --- |
| `status` | object | Current transport class, capability, warmup, timing-quality, and degraded state. |
| `messages` | object | Bounded recent-message summary: `count`, `capacity`. |
| `periodicity` | object | Bounded periodicity summary: `count`, `capacity`. |
| `counters` | object | Overflow counters: `series_budget_overflow_total`, `periodicity_budget_overflow_total`. |

`status.capability` fields:

| Field | Meaning |
| --- | --- |
| `active_supported` | The runtime can observe its own active traffic on this transport. |
| `passive_supported` | The runtime/transport topology supports the passive observe-first path. |
| `broadcast_supported` | The passive path is able to serve broadcast-derived observe-first behavior. |
| `passive_available` | `true` only when passive capability has reached `available`. |
| `passive_state` | One of `unavailable`, `warming_up`, `available`. |
| `passive_reason` | Present when the passive path is unavailable. Current runtime reasons are `startup_timeout`, `reconnect_timeout`, `socket_loss`, `flap_dampened`, `unsupported_or_misconfigured`, and `capability_withdrawn`. |
| `endpoint_state` | Passive tap endpoint lifecycle state from the runtime. |
| `tap_connected` | Current passive tap connection flag. |

`status.warmup` fields:

| Field | Meaning |
| --- | --- |
| `state` | Matches the bounded state set `unavailable`, `warming_up`, `available`. |
| `blocker` | Current dominant warmup blocker when the path is not fully ready. |
| `elapsed_seconds` | Current warmup-session elapsed time when the runtime has one. |
| `completed_transactions` | Number of passive completed transactions counted for the current session. |
| `required_transactions` | Threshold required for normal warmup completion. |
| `completion_mode` | Current/last completion mode when known. |

`status.timing_quality` fields:

| Field | Meaning |
| --- | --- |
| `active` | Current timing quality for active-path observations. |
| `passive` | Current timing quality for passive-path observations. |
| `busy` | Current timing quality for busy-time accounting. |
| `periodicity` | Current timing quality for periodicity accounting. |

The timing-quality values are `estimated` and `unavailable`.

`status.degraded` fields:

| Field | Meaning |
| --- | --- |
| `active` | `true` when degraded reasons are present. |
| `reasons` | Bounded degraded-reason list. It includes passive unavailability reasons and `dedup_degraded`. |

`status.startup` fields (semantic startup block):

| Field | Meaning |
| --- | --- |
| `phase` | Current semantic startup phase (`BOOT_INIT`, `CACHE_LOADED_STALE`, `LIVE_WARMUP`, `LIVE_READY`, `DEGRADED`). |
| `last_updated_at` | Time of the last semantic startup state update, as an RFC 3339 timestamp string. Omitted when the runtime has no update time; GraphQL returns null in that case. |
| `cache_epoch` | Current cache epoch counter. |
| `live_epoch` | Current live epoch counter. |
| `reason` | Additive. `no_supported_heat_source_path` while the semantic poller has no supported heat-source data path: no B524 root and no boiler-class heat source, while the inventory holds a heat-pump-class identity, and the process has not discovered a root before and the product catalog classifies no inventory identity as a controller. Omitted when no reason applies, so existing outputs are unchanged. |

See [Startup reason](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/architecture/startup-semantic-fsm.md#startup-reason-without-a-supported-heat-source-data-path)
for the evaluation and clearing rules.

### `query.bus_messages`

The recent bus messages that the driver retains.

| Field | Type | Meaning |
| --- | --- | --- |
| `status` | object | Same status as `query.bus_summary`. |
| `count` | integer | Number of retained recent-message records in the bounded store. |
| `capacity` | integer | Store capacity for recent-message retention. |
| `items` | array | The retained records. |

`items[]` fields:

| Field | Type | Meaning |
| --- | --- | --- |
| `scope` | string | Runtime traffic scope classification such as active or passive. |
| `family` | string | Family classifier such as `B509`, `B524`, or `other`. |
| `frame_type` | string | Frame-shape classifier from the observability store. |
| `outcome` | string | Runtime outcome classifier such as success or timeout. |
| `observed_at` | RFC3339 timestamp | Gateway observation timestamp. |
| `source_address` | integer | Source device address. |
| `target_address` | integer | Target device address. |
| `request_len` | integer | Request frame length in bytes. |
| `response_len` | integer | Response frame length in bytes. |

Ordering and bounds:

- `count` and `capacity` describe the whole bounded store.
- Over MCP the value holds every retained record. The GraphQL field takes `limit`
  and then returns the newest records in retained order.

### `query.bus_periodicity`

The periodicity summaries that the driver retains.

| Field | Type | Meaning |
| --- | --- | --- |
| `status` | object | Same status as `query.bus_summary`. |
| `count` | integer | Number of retained periodicity tuples in the bounded store. |
| `capacity` | integer | Configured periodicity-tuple capacity. |
| `items` | array | The retained periodicity tuples. |

`items[]` fields:

| Field | Type | Meaning |
| --- | --- | --- |
| `source_bucket` | string | Normalized source bucket key used by the store. |
| `target_bucket` | string | Normalized target bucket key used by the store. |
| `primary` | integer | Primary opcode byte. |
| `secondary` | integer | Secondary opcode byte. |
| `family` | string | Family classifier such as `B509` or `B524`. |
| `state` | string | Per-tuple periodicity state. `warming_up` or `available`. |
| `last_seen` | RFC3339 timestamp | Most recent observation for this tuple. |
| `sample_count` | integer | Number of samples accepted into the tuple summary. |
| `last_interval` | string | Last observed interval, when available. |
| `mean_interval` | string | Mean interval, when available. |
| `min_interval` | string | Minimum interval, when available. |
| `max_interval` | string | Maximum interval, when available. |

Periodicity semantics:

- Per-tuple `state` stays local to that tuple. Overall passive availability and
  timing-quality state still come from the top-level `status`.
- Retained periodicity entries may still be returned while overall passive
  capability is unavailable. Consumers must not treat a non-empty `items` list
  as proof that the passive path is currently healthy.
- Interval fields are optional. The surface omits them when the runtime does
  not yet have a value to publish.

### `query.watch_summary`

The state of the register watch. Its fields are described in
[watch-summary.md](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/api/watch-summary.md).

## Implemented Surface

The machine-readable tables below are the complete scoped registration inventory.

### Checked registration inventory

**Conclusion: Proven** registration coverage in synthetic discovery profiles.
This is implementation evidence, not native protocol evidence or physical
qualification. Deployment configuration and physical state remain Unknown.
`implemented` means registration in the named production-composition profiles;
`target` means structural helper coverage only, with no production enablement
claim. Target profiles can also enumerate constructor tools. The lifecycle
provider SPI and uncomposed helpers are not promoted by this inventory.

The checker expands each comma-separated profile into a distinct entry and
compares name, surface, profile, condition and implementation source. The
profile table is closed; additions require documentation review. Availability
is a registration condition, not a guarantee that a listed service can answer.
Only these marked tables are parsed; unrelated prose remains editable.

mcp-profiles:start

| Profile | Surface | Classification |
|---|---|---|
| constructor | ordinary | implemented |
| ordinary_composed | ordinary | implemented |
| runtime_disabled | ordinary | implemented |
| runtime_enabled | ordinary | implemented |
| semantic_disabled | ordinary | implemented |
| semantic_enabled | ordinary | implemented |
| target_outback | ordinary | target |

mcp-profiles:end

End of the profile table.

The registration inventory follows.

mcp-inventory:start

| Tool | Surface | Profiles | Availability condition | Implementation source | Classification |
|---|---|---|---|---|---|
| driver_member_get | ordinary | ordinary_composed | shared runtime tree present | mcp/driver_members.go | implemented |
| driver_members_list | ordinary | ordinary_composed | shared runtime tree present | mcp/driver_members.go | implemented |
| driver_method_call | ordinary | ordinary_composed | shared runtime tree present | mcp/driver_members.go | implemented |
| driver_namespaces_list | ordinary | ordinary_composed | shared runtime tree present | mcp/driver_members.go | implemented |
| helianthus_runtime_get | ordinary | ordinary_composed | all composed ordinary optional providers present | mcp/runtime_control.go | implemented |
| helianthus_runtime_get | ordinary | runtime_disabled | runtime service absent | mcp/runtime_control.go | implemented |
| helianthus_runtime_get | ordinary | runtime_enabled | runtime service present | mcp/runtime_control.go | implemented |
| helianthus_runtime_list | ordinary | ordinary_composed | all composed ordinary optional providers present | mcp/runtime_control.go | implemented |
| helianthus_runtime_list | ordinary | runtime_disabled | runtime service absent | mcp/runtime_control.go | implemented |
| helianthus_runtime_list | ordinary | runtime_enabled | runtime service present | mcp/runtime_control.go | implemented |
| helianthus_runtime_restart | ordinary | ordinary_composed | all composed ordinary optional providers present | mcp/runtime_control.go | implemented |
| helianthus_runtime_restart | ordinary | runtime_disabled | runtime service absent | mcp/runtime_control.go | implemented |
| helianthus_runtime_restart | ordinary | runtime_enabled | runtime service present | mcp/runtime_control.go | implemented |
| helianthus_runtime_start | ordinary | ordinary_composed | all composed ordinary optional providers present | mcp/runtime_control.go | implemented |
| helianthus_runtime_start | ordinary | runtime_disabled | runtime service absent | mcp/runtime_control.go | implemented |
| helianthus_runtime_start | ordinary | runtime_enabled | runtime service present | mcp/runtime_control.go | implemented |
| helianthus_runtime_status_get | ordinary | constructor, ordinary_composed, runtime_disabled, runtime_enabled, semantic_disabled, semantic_enabled | always: NewServer | mcp/server_tools.go | implemented |
| helianthus_runtime_status_get | ordinary | target_outback | always: NewServer | mcp/server_tools.go | target |
| helianthus_runtime_stop | ordinary | ordinary_composed | all composed ordinary optional providers present | mcp/runtime_control.go | implemented |
| helianthus_runtime_stop | ordinary | runtime_disabled | runtime service absent | mcp/runtime_control.go | implemented |
| helianthus_runtime_stop | ordinary | runtime_enabled | runtime service present | mcp/runtime_control.go | implemented |
| modbus_v1_outback_axs_status_get | ordinary | target_outback | target/uncomposed structural provider; not a production enablement claim | mcp/outback_axs_v1.go | target |
| semantic_v1_catalog_get | ordinary | ordinary_composed | shared runtime tree present | mcp/semantic_graph.go | implemented |
| semantic_v1_lens_get | ordinary | ordinary_composed | shared runtime tree present | mcp/semantic_graph.go | implemented |
| semantic_v1_resources_list | ordinary | ordinary_composed | shared runtime tree present | mcp/semantic_graph.go | implemented |
| semantic_v1_snapshot_get | ordinary | ordinary_composed | all composed ordinary optional providers present | mcp/semantic_snapshot.go | implemented |
| semantic_v1_snapshot_get | ordinary | semantic_disabled | shared semantic provider absent; discovery remains configured | mcp/semantic_snapshot.go | implemented |
| semantic_v1_snapshot_get | ordinary | semantic_enabled | shared semantic provider present | mcp/semantic_snapshot.go | implemented |
| semantic_v1_traverse | ordinary | ordinary_composed | shared runtime tree present | mcp/semantic_graph.go | implemented |

mcp-inventory:end

End of the registration inventory.

### Members with a fixed contract

These members of the namespace `ebusreg` are values and methods, not tools. The tests
of this repository compare their text with the contract.

- Device values of the namespace `ebusreg`
  - `query.devices`
  - `query.device`
    - **Conclusion: Proven.**
    - JSON response items carry `discovery_source` and
      `verification_state` fields (P3.5). `discovery_source` is one of
      `passive_observed | static_seed | active_confirmed`;
      `verification_state` is one of
      `candidate | corroborated_pending | identity_confirmed`.
      The merged driver writes `corroborated` for the second state; this
      [open difference](graphql.md#current-device-face-discovery-provenance)
      is not decided.
      <!-- publication-audit: machine-checked-record start -->
      The label contract was accepted at reviewed gateway
      HEAD `77b898633672e123a05d39a3cf46398cce2d72ab`. The reviewed and merge
      tree is identical at `bb8f59fed4be68104d8ab206f55f7f32ea33e031`; the
      accepted squash merge on gateway `main` is
      `f5cd9c51c60bdf422e8fc1b5690fbde52a393be3`; and the accepted registry
      dependency is `e24532a50caa00c113751b98b88239e045d731e8`.
      <!-- publication-audit: machine-checked-record end -->
      Both are `null` when the registry has no slot record for the
      address. In the list of devices the labels reflect the entry's
      canonical primary address; this value is an object with one
      record for each address, and the labels reflect that address. Each face retains its original
      discovery source when verification advances: a static-seeded face
      remains `static_seed`, a passively discovered face remains
      `passive_observed`, and `active_confirmed` applies only when active
      discovery created that face. Passive corroboration may advance the
      independent verification state to `corroborated_pending`; identity
      confirmation may advance it to `identity_confirmed`. Neither event
      rewrites `discovery_source`.
      Per the
      [`05-static-seed-provenance`](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/architecture/atr/05-static-seed-provenance.md)
      ATR, addresses planted by the productids static seed table MUST
      initially surface as `static_seed/candidate`. Passive or active
      verification changes only `verification_state`; it MUST NOT rewrite
      the face's `static_seed` discovery source.
  - `query.vaillant_regulator_capability`
- Setting methods of the namespace `ebusreg`
  - `set_system_config`
    - Call it with `driver_method_call`.
    - Its input is a JSON object with `field` and `value`, both strings; `field` accepts exactly the system setter keys of [Accepted system, zone and boiler setter keys](#accepted-system-zone-and-boiler-setter-keys), such as `dhw_outdoor_bivalence_temperature_limit`.
    - Returns the standard `meta`, `data`, `error` envelope, with
      `meta.contract`, `meta.consistency`, `meta.data_timestamp` and
      `meta.data_hash`. The call uses `LIVE` consistency.
    - An accepted write returns `data.native`, the base64 form of
      `{"success":true,"error":null}`. A bound rejection returns `data.native` with
      `success` false and an `error` naming the active bound,
      with top-level `error: null` and MCP `isError: false`,
      before any bus write. Error text includes
      `controller profile <identity> allows [min, max]` or
      `controller identity unmatched (<reason>): conservative policy bound
      [-20, 50] applies`.
    - `data.error` says that the call itself failed, for example because a member of
      the input is missing.

## System Bound Payload Contract

The driver enforces the bound in its method `set_system_config`, called with
`driver_method_call`.
The contract test [`tests/test_system_config_bound_contract.py`](https://github.com/Project-Helianthus/helianthus-docs/blob/main/tests/test_system_config_bound_contract.py)
in this repository pins the documented members and examples.

The value `query.system` publishes `config.dhw_outdoor_bivalence_temperature_limit_bound`.
Its `source` is `controller_profile` with `profile`, or `unmatched_policy`
with `reason`. The reason values are `unknown_profile`, `unknown_register`,
`unqualified_bound` and `invalid_bound`. The `reason` of a profile bound and the
`profile` of an unmatched policy are empty strings in MCP and GraphQL. The required boolean
`narrowed_only` is true for every `controller_profile` bound and false for
`unmatched_policy` (GraphQL: `narrowed_only: Boolean!`). A profile identifies
an observation context, not an installation. Its bound is a **Hypothesis**
for the target installation and can only narrow the policy window `-20..50`:
`min = max(profile min, -20)`, `max = min(profile max, 50)`. An empty
intersection uses `unmatched_policy` with reason `invalid_bound`; otherwise
the source and profile identity remain `controller_profile`.
The empty-intersection fallback bound is the policy window `-20..50`.
Widening needs installation-qualified evidence, which no seeded profile
provides. The BASV0 profile bound `-20..20` narrows the window on a qualified
match.

The policy window equals the range the gateway accepted before profiles existed,
so v1 clients see no change, and narrowing applies only on a qualified profile
match (none is reachable until identities are acquired at discovery, gateway
[#1034][gateway-bound-discovery]).
Unmatched controllers (unknown identity, unseeded family, missing API qualifier,
profile without this selector, or an unqualified or invalid profile bound) use
`min_c: -20`, `max_c: 50` and `source: unmatched_policy` with the reason codes
above.

The following fragments of the decoded value pin the two resolved shapes. The
profile fragment illustrates a matched observation context; current discovery
still uses the unmatched policy as described below.

```json
{
  "config": {
    "dhw_outdoor_bivalence_temperature_limit_bound": {
      "min_c": -20,
      "max_c": 20,
      "narrowed_only": true,
      "source": "controller_profile",
      "reason": "",
      "profile": "BASV0/SW0217/HW8803/API1.1"
    }
  }
}
```

```json
{
  "config": {
    "dhw_outdoor_bivalence_temperature_limit_bound": {
      "min_c": -20,
      "max_c": 50,
      "narrowed_only": false,
      "source": "unmatched_policy",
      "reason": "unknown_profile",
      "profile": ""
    }
  }
}
```

Before the first resolution, MCP and GraphQL return `null` for
`dhw_outdoor_bivalence_temperature_limit_bound`.

## Semantic Payload Notes

### Post-M9 FM5 Contract

The verdict is the value `query.fm5_interpretation` of the eBUS driver namespace
`ebusreg`, and no v2 tool or legacy alias is introduced. The tool `driver_member_get`
reads it. Its availability is stated only by the checked
registration inventory above; this section freezes the response contract. The value
returns `null` until the first coherent structural classification; it never fabricates
`GPIO_ONLY` or `ABSENT` during bootstrap. The merged driver writes empty strings where
this contract says `null`; the
[open differences](graphql.md#fm5-interpretation-verdict) are not decided. Once available, its target object contains exactly
`mode`, `degraded_reason`, and `evidence_revision`. Structural `mode` is the
last coherent classification and does not change on a transient acquisition
failure. A healthy current `INTERPRETED` result and a fresh coherent `ABSENT`
result have no reason; `GPIO_ONLY` carries only
`CONFIGURATION_NOT_INTERPRETABLE`; a transient provider-owned reason may
accompany the unchanged retained structural mode. `evidence_revision` binds
the tuple to one acquisition result. Consumers must not infer the reason from empty
solar/cylinder payloads. The closed mode/reason semantics are frozen in
[`eebus-operator-admin.md`](https://github.com/Project-Helianthus/helianthus-docs-eebus/blob/main/api/eebus-operator-admin.md).
The older FM5 mode scalar is not a substitute for the degradation verdict.

- The circuits member of the eBUS driver exposes explicit per-circuit ownership as `managing_device`.
- `managing_device.role` is always present and is one of `REGULATOR`, `FUNCTION_MODULE`, or `UNKNOWN`.
- `managing_device.device_id` and `managing_device.address` are populated only when the gateway has ownership evidence for the current topology.
- `query.energy_totals` is null until the driver has accepted its first energy
  point. Energy is not persisted, so this holds after every restart until the first
  accepted point.
- The range of `dhw_outdoor_bivalence_temperature_limit` uses only what discovery
  already knows about the controller; it sends no request on the bus. A controller
  swapped at the same address keeps the registry identity until that metadata
  changes, so the identity can be stale. A write through `invoke` always applies the
  unmatched policy. Every numeric setting rejects `NaN` and infinity before
  encoding, with `success: false` and no request on the bus. See
  [System Config Write Bounds](graphql.md#system-config-write-bounds).

[gateway-bound-discovery]:
  https://github.com/Project-Helianthus/helianthus-gateway/issues/1034

## RPC Method Reference - Vaillant System Plane

Methods that `invoke` of the namespace `ebusreg` reaches on the `system` plane of a
controller.

### `read_timer`

Reads per-day weekly schedule timer programs via B524 opcode `0x03`.

**Intent:** `READ_ONLY`

| Param | Type | Required | Description |
| --- | --- | --- | --- |
| `source` | byte | yes | Initiator address (gateway = 113) |
| `sel1` | byte | yes | Timer selector 1 (controller-specific) |
| `sel2` | byte | yes | Timer selector 2 (controller-specific) |
| `sel3` | byte | yes | Timer selector 3 (controller-specific) |
| `weekday` | byte | yes | Weekday index: `0x00=Mon .. 0x06=Sun` |

**Wire format:** `[0x03, SEL1, SEL2, SEL3, WD]`

**Response fields:** `opcode`, `sel1`, `sel2`, `sel3`, `weekday`, `value` (raw
timer bytes), `slot_count` (number of time slots). When the controller returns
no data, `value` is invalid.

### `read_raw`

Raw opcode passthrough for investigation. Sends caller-provided payload bytes
verbatim on B524.

**Intent:** `MUTATE` (requires `allow_dangerous: true` and `idempotency_key`)

| Param | Type | Required | Description |
| --- | --- | --- | --- |
| `source` | byte | yes | Initiator address (gateway = 113) |
| `payload` | `[]byte` | yes | Raw opcode bytes (1-16 bytes) |

**Response fields:** `request_payload` (echo of sent bytes), `response_payload`
(controller response), `value` (alias for response_payload). When no response
data, `value` is invalid.

**Safety note:** This method is intentionally `readOnly: false` because it can
send arbitrary opcodes including mutating ones (for example `0x04` timer
write). The gateway enforces `allow_dangerous` and idempotency gates.

## Plane Boundary Note

Vocabulary: the `plane` argument of `invoke` and the `planes` of a device name a
registry plane, a per-device method bundle of the eBUS registry. It is not a
plane, a lens or a target projection of the
[common semantic contract](https://github.com/Project-Helianthus/helianthus-docs-semantic/blob/main/api/v1/graph.md).

- `scan` is treated as a cross-device discovery layer and is not modeled as a
  heat-source class plane.
- Heat-source planes (for class-specific modeling) are documented under
  architecture decisions and class design docs.

## MCP-first Usage in Development

Helianthus uses MCP as the first integration surface for new capabilities. The
development order is:

1. MCP prototype and stabilization
2. GraphQL parity after MCP determinism/contract gates are green
3. Consumer rollout (HA and others) after GraphQL parity

The architecture model and gates are documented in:

- [architecture/mcp-first-development.md](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/architecture/mcp-first-development.md)
- [architecture/bus-observability-v2.md](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/architecture/bus-observability-v2.md)
- [api/watch-summary.md](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/api/watch-summary.md)

## Naming and writable boundary

Only a registered tool name is accepted; there is no alias. The setter surface with
its keys and its write authority is described in
[config-setter-mutation-surface.md](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/architecture/config-setter-mutation-surface.md).

The circuit configuration setter accepts these selector-qualified fields under group `0x02`; existing routes, types and bounds are unchanged.

| Field | Register | Type and bound |
| --- | --- | --- |
| `circuit_heating_curve_factor` | `0x000F` | float32, 0.1–4.0 |
| `heating_circuit_flow_temperature_setpoint_maximum` | `0x0010` | float32, 15–80 |
| `circuit_flow_temperature_setpoint_minimum` | `0x0012` | float32, 5–30 |
| `heating_circuit_outdoor_temperature_limit_maximum` | `0x0014` | float32, 15–30 |
| `circuit_room_temperature_influence_mode` | `0x0015` | enum_u16, unchanged accepted values |
| `circuit_cooling_enabled` | `0x0006` | bool_u8 |

F56b is a partial control-withdrawal and width-evidence boundary: `frostProtC` and `frost_prot_c` are rejected without dispatch. No enum writer is defined. The raw provisional read representation and width evidence remain unchanged.

### Accepted system, zone and boiler setter keys

The system, zone and boiler setters accept exactly the keys below as their `field` argument; they are the methods `set_system_config`, `set_zone_config` and `set_boiler_config`. Each key is the canonical register name of its selector in [the B524 register names](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/protocols/vaillant/fixtures/b524-op02-register-names.csv) or [the native B509 correspondence](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/protocols/vaillant/fixtures/b509-register-name-correspondence.csv). Any other key, a previous spelling included, is rejected before dispatch; there is no alias and no second spelling. The previous spellings remain only in the documentary columns of the register maps. Native meaning remains governed by [the B524 register identities](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/protocols/vaillant/ebus-vaillant-b524.md) and the B509 correspondence; types and bounds are the existing ones.

#### System setter keys

| Key | Opcode / group / instance / register | Value type | Existing bound |
| --- | --- | --- | --- |
| `dhw_outdoor_bivalence_temperature_limit` | `0x02 / 0x00 / 0x00 / 0x0001` | float32 | Resolved per controller inside the policy window -20–50; see [System Bound Payload Contract](#system-bound-payload-contract) |
| `room_humidity_limit_maximum` | `0x02 / 0x00 / 0x00 / 0x000E` | uint16 | 30–80 |
| `adaptive_heating_curve_enabled` | `0x02 / 0x00 / 0x00 / 0x0014` | bool_u8 | Boolean |
| `heating_outdoor_bivalence_temperature_limit` | `0x02 / 0x00 / 0x00 / 0x0023` | float32 | -20–30 |
| `heating_flow_temperature_setpoint_maximum_at_heat_pump_fault` | `0x02 / 0x00 / 0x00 / 0x0026` | float32 | 20–80 |
| `maintenance_date` | `0x02 / 0x00 / 0x00 / 0x002C` | date_hda3 | Existing date validation |
| `dhw_flow_temperature_setpoint_maximum` | `0x02 / 0x00 / 0x00 / 0x0046` | float32 | 15–80 |
| `installer_name` | `0x02 / 0x00 / 0x00 / 0x006C` and `0x006D` | cstring_pair: one text over `installer_name_prefix` and `installer_name_suffix` | Existing text validation |
| `installer_phone_number` | `0x02 / 0x00 / 0x00 / 0x006F` and `0x0070` | cstring_pair: one text over `installer_phone_number_prefix` and `installer_phone_number_suffix` | Existing text validation |
| `installer_access_code` | `0x02 / 0x00 / 0x00 / 0x0076` | uint16 | 0–999 |

#### Zone setter keys

| Key | Opcode / group / instance / register | Value type | Existing bound |
| --- | --- | --- | --- |
| `zone_room_temperature_setpoint_at_holiday` | `0x02 / 0x03 / selected zone / 0x0005` | float32 | 5–30 |
| `heating_zone_operating_mode` | `0x02 / 0x03 / selected zone / 0x0006` | enum_u16 | `off`, `auto`, `manual`. Provisional: the representation is not established; the relation to `OP=0x02, GG=0x03, RR=0x0006` (same name) is not established. |
| `zone_room_temperature_setpoint_at_quick_veto` | `0x02 / 0x03 / selected zone / 0x0008` | float32 | 5–30 |
| `heating_zone_room_manual_temperature_setpoint` | `0x02 / 0x03 / selected zone / 0x0022` | float32 | 5–30 |
| `zone_quick_veto_time` | `0x02 / 0x03 / selected zone / 0x0026` | float32 | 0.5–12 |

Runtime input keys `DriverID` and `ExpectedRevision` remain emitted provisional exceptions: which structural spellings can express their existing identity and optimistic revision without changing the closed request shape?

#### Boiler setter keys

The boiler setter accepts `field` and `value` strings. These routes are implementation behavior; the [native B509 correspondence](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/protocols/vaillant/fixtures/b509-register-name-correspondence.csv) governs interpretation. Two questions stay open: the partial-load unit, and which devices of the class use selector `0x0E04` or `0xA500` for the maximum heating flow temperature setpoint.

| Key | B509 register selector | Value type | Existing bound |
| --- | --- | --- | --- |
| `maximum_heating_flow_temperature_setpoint` | `0x0E04`; existing alternate `0xA500` | DATA2c | 20–80 |
| `maximum_dhw_flow_temperature_setpoint` | `0x0F04` | DATA2c | 30–65 |
| `heating_partial_load_power` | `0x0704` | UCH | Whole number 0–40 |
| `dhw_partial_load_power` | `0x0804` | UCH | Whole number 0–40 |
| `installer_phone_number` | `0x8104` | HEX:8 | Raw string of 16 hex characters; existing BCD-digit input validation |
| `central_heating_pump_mode` | `0x4904` | UCH | Existing integer validation. Provisional: the meaning of this register is open (candidate: central heating pump mode; another reading: installer access code), so the name of this key is not final until that question is resolved. |

The selector columns identify registers, not new writable native semantics; no value or unit conversion follows from naming.
