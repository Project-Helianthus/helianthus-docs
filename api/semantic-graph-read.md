# Semantic graph read

Status: implemented. The gateway serves four reads of the SemReg graph through
GraphQL and MCP. They cover the resources of the installation, the relations
between them, the content of a lens and the element catalog. Tool and field names
are pre-stable until 1.0 under [the MCP policy](mcp.md#current-status).

The rules belong to the
[semantic graph contract](https://github.com/Project-Helianthus/helianthus-docs-semantic/blob/main/api/v1/graph.md)
in `helianthus-docs-semantic`. This page cites them by identifier and states what
a client sends and receives. The code is
[`graphql/semantic_graph.go`](https://github.com/Project-Helianthus/helianthus-gateway/blob/main/graphql/semantic_graph.go)
and
[`mcp/semantic_graph.go`](https://github.com/Project-Helianthus/helianthus-gateway/blob/main/mcp/semantic_graph.go).

## The reads

| Read | GraphQL field | MCP tool | Rule |
| --- | --- | --- | --- |
| Listing | `semantic_resources` | `semantic_v1_resources_list` | ENT-2 |
| Traversal | `semantic_traversal` | `semantic_v1_traverse` | TRV-1 to TRV-8 |
| Lens retrieval | `semantic_lens` | `semantic_v1_lens_get` | LRS-1 to LRS-6 |
| Element catalog | `semantic_element_catalog` | `semantic_v1_catalog_get` | API-3 |

The [snapshot read](semantic-snapshot-read.md) gives the detail of one asset. Its
asset identifiers come from a listing or from the member list of any result here.

For one cut and one request both surfaces carry the same canonical record
(API-2). A GraphQL field returns the record as one string of canonical JSON, so
it has no sub-selection. An MCP tool returns it as `data` of the usual envelope,
and `meta.data_hash` is the SHA-256 of the same bytes.

These reads show SemReg only. A native value or register is read in the
[namespace of its driver](mcp.md#driver-namespaces).

## Arguments

An argument that this table does not name is refused; see [Errors](#errors).

| Argument | Listing | Traversal | Lens | Meaning |
| --- | --- | --- | --- | --- |
| `page_size` | required | required | required | Entries per page |
| `page_token` | optional | optional | optional | `next_page` of the page before; send it with the `cut_id` of that page |
| `cut_id` | optional | optional | optional | Read exactly this cut |
| `kind` | optional | no | no | Only resources of this kind, for example `resource.inverter` |
| `plane` | optional | no | no | Only resources in this plane |
| `entry` | no | required | required | Where to start; see below |
| `direction` | no | required | required | `outgoing`, `incoming` or `both`, along the relation's own `from` and `to` |
| `depth` | no | required | required | Number of steps from the entry; 0 is the entry itself |
| `lens` | no | optional | required | Lens identifier |
| `planes` | no | optional | no | Planes whose relations are followed |
| `definitions` | no | optional | no | Relation definitions to follow, each with `id`, `version` and `owner` |

The catalog read takes no argument.

A traversal names either `lens` or `planes`, never both. `definitions` goes with
`planes`. Without it, every relation of the planes is followed.

`entry` is an object with `kind`:

| `entry.kind` | Starts from |
| --- | --- |
| `resource` | The one resource in `entry.resource` |
| `lens_roots` | Every current resource whose kind is a root kind of the lens |
| `sites` | Every current site of the installation |

The planes are `physical`, `energy`, `hydraulic`, `control`, `diagnostic` and
`provenance`. The catalog read lists the lenses with their question, planes, root
kinds and depth.

## Result members

| Member | Listing | Traversal | Lens |
| --- | --- | --- | --- |
| Cut identifier | `cut_id` | `cut_id` | `cut.cut_id` |
| Completeness | `completeness` | `completeness` | `cut.completeness` |
| Assets in the cut | `members` | `members` | `cut.members` |
| Assets left out, with the reason | `not_included` | `not_included` | `cut.not_included` |
| Catalog digest | `catalog` | `catalog` | `catalog` |
| Resources | `resources` | `resources`, each with `depth` | `resources`, each with `depth`, `asset_id` and the full `resource` |
| Relations | none | `relations` | `relations`, each with `coherence` and `in_plane` |
| Values | none | none | `facts`, `services`, `capabilities` |
| Statements that a relation does not exist | none | none | `absences` |
| Problems found in the cut | none | none | `findings` |
| Where the walk stopped | none | `frontier` | `frontier` |
| Next page | `next_page` | `next_page` | `next_page` |

A listed resource has `resource_id`, `kind`, `asset_id` and `planes`. A member has
`asset_id` and `snapshot_id`. A fact of a lens has its `candidates`, `conflicts`
and `evaluation`, its `aggregation` and its `direction`. Quantities are in SI
units.

The catalog result has `digest`, `status`, `planes`, `lenses`, `entries` and
`field_metadata`. The field metadata states the value kind, unit, minimum, maximum
and symbols that a pack declares for a field.

## One cut per read

A listing, a traversal and a lens retrieval are each answered from one graph cut
and carry its identifier (CUT-1). Without `cut_id` it is the newest cut. A client
must not combine parts of two cuts in one answer, one page sequence or one object
of its own.

The catalog read carries no cut identifier and cannot be pinned to a cut. Its
`digest` identifies the catalog. A result that was read with the same catalog has
the same value in `catalog`.

To read the next page, repeat the same request with `page_token` set to
`next_page` and `cut_id` set to the cut identifier of the page that gave the
token: `cut_id` of a listing or a traversal, `cut.cut_id` of a lens. The token
belongs to its cut and its request. It does not select the cut: without `cut_id`
the read takes the newest cut, and the token of an earlier cut is refused with
`revision_conflict`.

The gateway keeps the newest cut and each cut that an unexpired page token names:
at most 8 cuts, each for at most 120 seconds after it stopped being the newest
(CUT-3). A `cut_id` that is no longer kept is refused with `revision_conflict`.
The gateway never answers from another cut instead. The machine-to-machine listener
serves the newest cut only and refuses a kept earlier cut too; see
[its graph reads](../docs/platform/public-graphql-m2m-v1.md#graph-reads).

There is no global revision. To find out whether anything changed, compare cut
identifiers.

## Partial results, absence and conflict

**Partial.** `completeness` is `complete` or `partial`. A partial cut lists each
asset that it left out in `not_included`, with one reason. Present such a result
as partial (CUT-4).

| Reason | Meaning |
| --- | --- |
| `source_unavailable` | The source of the asset cannot be read now |
| `publication_withheld` | The publication of the asset is not served |
| `excluded` | Two assets state the same identity |
| `ungraphed` | The asset publishes outside the graph |

**Stopped walk.** A resource at which a walk stopped is in `frontier` with the
reason `depth_limit` or `fanout_limit` and the number of relations `not_followed`
(TRV-6). Nothing is dropped silently.

**Empty.** An empty result is not an error. `entry_status` is `no_site` when the
installation has no site and `no_lens_root` when no resource is a root of the
lens.

**Absent.** `absences` holds the statements that a relation does not exist. When a
result has neither a relation nor such a statement, the relation is unknown, not
absent (LRS-3).

**Conflict.** A lens shows candidates that disagree, with their `conflicts`. No
candidate is chosen or removed. A relation is a current edge only when its
`state` is `qualified` and its `coherence` is `coherent`. A lens shows the other
relations with `in_plane: false`; they add no resource (LRS-2). The other values
of `coherence` are `stale`, `dangling`, `outside_cut`, `excluded` and `conflict`.
The `kind` of a finding is `duplicate_identity`, `same_unit`,
`contradicted_absence`, `anchor_parent_unresolved` or `ungraphed`.

## Bounds

The bounds are those of TRV-5, TRV-6 and ENT-2. Beyond a bound the read is
refused with `bounds_exceeded`. The one exception is the number of relations
followed per resource and definition: the walk goes on, and the resource is in
`frontier` with `fanout_limit`. A `page_size` below 1 is `invalid_value`.

| Bound | Value |
| --- | --- |
| `page_size` | 1 to 4096 |
| `depth` | The depth of the lens; 32 for a lens that states none and for planes |
| Relations followed per resource and definition | 256 |
| Resources in one walk | 4096 |
| Relations in one walk | 8192 |
| Entries in `frontier` | 4096 |
| Assets in one cut | 256 |

## Errors

MCP gives the identifier as `error.code` with `isError: true` and `data: null`.
GraphQL gives it as `errors[].extensions.code` when the read itself refuses the
request.

GraphQL checks the request against the schema before the read runs. An unknown
argument or input member, a missing required argument and a literal of another type
fail there. Such an answer has `data: null` and errors without `extensions.code`, so a client
must not wait for `invalid_value`. For example, a listing without `page_size` answers:

```json
{
  "data": null,
  "errors": [
    {
      "message": "Field \"semantic_resources\" argument \"page_size\" of type \"Int!\" is required but not provided.",
      "locations": [{"line": 1, "column": 2}]
    }
  ]
}
```

The value of a variable is not checked as strictly. The local `/graphql` endpoint
converts it to the declared type, and the read runs with the converted value. For an
`Int!` variable, `"4"` is read as 4, `4.7` as 4 and `true` as 1. For a `String`
variable, `5` is read as `"5"`. Only a value that cannot be converted, such as `"x"`
for an `Int!`, fails before the read. A client must not rely on a refusal of a
variable of another type.

| Identifier | Cause |
| --- | --- |
| `invalid_value` | `page_size` is below 1; `depth` is negative; `entry` does not fit its kind; a page token is malformed; a traversal names both a lens and planes, or neither. MCP only: an argument is unknown or has another type, or `page_size` is absent |
| `invalid_enum` | An unknown direction, entry kind or plane |
| `missing_member` | MCP only: `depth` is absent |
| `membership_missing` | The lens is unknown, or a definition is not in a requested plane |
| `dangling_reference` | The entry resource is not current in the cut |
| `bounds_exceeded` | The request or the result is beyond a bound |
| `revision_conflict` | The cut is no longer kept, or the page token belongs to another cut or request |

GraphQL answers `UNAVAILABLE` while no driver host is open. MCP does not list the
four tools then.

## Reading grants no command

A resource, a relation or a capability in a result says that it exists. It grants
no command (LRS-5). A change of a setting goes to the owner of the setting:
through the [operation route](semantic-operation-route.md) `semantic_operation` of
GraphQL, or through `driver_method_call` with a semantic method and its request
over MCP.

## Examples

The identifiers are pseudonyms. `<cut-digest>`, `<catalog-digest>`,
`<snapshot-a>` and `<snapshot-b>` stand for computed digests.

List the equipment of the installation over MCP:

```json
{
  "name": "semantic_v1_resources_list",
  "arguments": {"kind": "resource.equipment", "plane": "physical", "page_size": 4}
}
```

The `data` of a partial answer:

```json
{
  "catalog": "<catalog-digest>",
  "completeness": "partial",
  "cut_id": "<cut-digest>",
  "members": [
    {"asset_id": "asset:a", "snapshot_id": "<snapshot-a>"},
    {"asset_id": "asset:b", "snapshot_id": "<snapshot-b>"}
  ],
  "not_included": [
    {"asset_id": "asset:omitted", "reason": "source_unavailable"}
  ],
  "resources": [
    {"asset_id": "asset:a", "kind": "resource.equipment", "planes": ["physical"], "resource_id": "resource:equipment:a"},
    {"asset_id": "asset:b", "kind": "resource.equipment", "planes": ["physical"], "resource_id": "resource:equipment:b"}
  ]
}
```

The two GraphQL examples are for the local `/graphql` endpoint. The machine-to-machine
listener takes only its
[fixed documents](../docs/platform/public-graphql-m2m-v1.md#requests-of-the-listener).

Read where the energy flows, over GraphQL:

```graphql
query {
  semantic_lens(
    lens: "lens.energy_flow"
    entry: { kind: "lens_roots" }
    direction: "both"
    depth: 2
    page_size: 100
  )
}
```

Follow one relation from a site:

```graphql
query {
  semantic_traversal(
    entry: { kind: "resource", resource: "resource:site" }
    planes: ["energy"]
    definitions: [{
      id: "infrastructure.relation.site_grid_connection"
      version: "1.0.0"
      owner: { kind: "pack", pack: { id: "helianthus.pack.infrastructure", version: "1.0.0" } }
    }]
    direction: "outgoing"
    depth: 1
    page_size: 2
  )
}
```
