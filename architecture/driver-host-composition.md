# Driver host composition

Status: implemented. This page describes the interface that a driver implements
to run in the gateway, how the gateway composes its drivers, and how a driver
adds its own elements to Portal, MCP and GraphQL. All interfaces are pre-stable
until Helianthus 1.0.

The contract of the interface belongs to `helianthus-docs-semantic`: the
[driver contract](https://github.com/Project-Helianthus/helianthus-docs-semantic/blob/main/api/v1/driver-contract.md).
This page cites its sections and does not repeat its rules. The code is in
[`semreg/v1/driver`](https://github.com/Project-Helianthus/helianthus-semreg/tree/main/semreg/v1/driver),
[`semreg/host`](https://github.com/Project-Helianthus/helianthus-semreg/tree/main/semreg/host)
and [`cmd/gateway`](https://github.com/Project-Helianthus/helianthus-gateway/tree/main/cmd/gateway).

## What a driver implements

A driver is a Go package with a public constructor. The constructor returns a
`Factory`. A driver imports `semreg/v1/driver` and no host.

| Interface | Methods | Meaning |
| --- | --- | --- |
| `Factory` | `Descriptor()`, `Plan(Config)`, `Construct(ctx, InstancePlan)` | `Descriptor` declares the driver kinds and families. `Plan` is pure: it opens nothing. `Construct` builds one planned instance |
| `Instance` | `Start(ctx, Session)`, `FenceWithdrawal()`, `Stop(ctx)` | `Start` returns after admission or a classified failure. `Stop` returns a `CloseReport`, whose `Confirmed` is false when the close could not be confirmed |
| `EarlyDispatcher` (optional) | `DispatchEarly(ctx, args)` | A factory that recognizes a command before the host reads its configuration |
| `TerminalFailureSource` (optional) | `TerminalFailure()` | A channel that an instance closes when its provider fails after a successful start |

The host gives a factory one `Config` per configured instance:

| Member | Content |
| --- | --- |
| `Instance` | The configured instance key |
| `Enabled` | The configured flag |
| `Transport`, `Options` | Two separate JSON operands that only the factory decodes |
| `SecretRef` | The optional opaque secret reference of this instance |

An `InstancePlan` names the driver, the instance, its `Transports` and its
`RetryPolicy`. A `TransportClaim` states whether its transport is `serialized` or
`exclusive`. Several instances of one kind run side by side.

### What an instance receives

`Start` receives a `Session`:

| Method | Use |
| --- | --- |
| `Native()` | Register the driver's own nodes, values, methods, views and streams |
| `Publisher()` | Publish facts, sources, setting routes and links in one transaction |
| `Prepare(mutate)` | Fill in the ownership, sequence and digest of a publication batch |
| `RegisterExecutor(route, executor)` | Serve the operation of one setting |
| `SemanticInput()` | Read SemReg: `Capture`, `Resume`, `RetrieveLens`, `SumMembers` |
| `ScopedOperations()` | Ask the owner of a setting for a change |
| `Calendar()` | The calendar of the installation |

The host also gives the optional port `ResourceIdentitySession`, whose
`ResourceIdentity()` allocates resource identifiers that survive a restart.

## The namespace of a driver

A driver registers its own elements on the native registry. Registration needs
no change in the gateway.

| Call | Registers |
| --- | --- |
| `Node` | A device or component node below the node of the instance |
| `ReadMember` | A readable value |
| `Method` | A native call with an encoded argument and result |
| `View` | A typed view over registered values |
| `ObserveMember` of `ObservedNativeRegistry` (optional) | A retained value with its raw bytes, receipt time, freshness, age and verification |
| `Stream` of `StreamingNativeRegistry` (optional) | An event stream |

Each member has the key `namespace`, `instance`, `node` and `local`. MCP and
GraphQL use the same key:

- MCP: the [`driver_` tools](../api/mcp.md#driver-namespaces).
- GraphQL: the [`<namespace>_` fields](../api/graphql.md#driver-namespaces).

A native value keeps its native unit. A value that SemReg holds is in SI and is
read with the [semantic graph reads](../api/semantic-graph-read.md).

## How the gateway composes its drivers

The gateway names its drivers in one file,
[`cmd/gateway/drivers.go`](https://github.com/Project-Helianthus/helianthus-gateway/blob/main/cmd/gateway/drivers.go).
`gatewayDriverFactories` returns the selected factories, and the gateway opens
one SemReg host with them.

| Driver kind | Module | Role |
| --- | --- | --- |
| `ebusreg` | `helianthus-ebusreg` | eBUS devices |
| `modbusreg` | `helianthus-modbusreg` | Modbus TCP and RS-485 devices |
| `canbusreg` | `helianthus-canbusreg` | CAN devices |
| `eebusreg` | `helianthus-eebusreg` | eeBUS partners, read and served |
| `matter` | `helianthus-matterreg` | [Matter output](northbound-output-hook.md#matter), in builds that contain it |

The flags of the gateway configure the usual instances. The flag
`-host-instances` adds more: a JSON array of host instances with `kind`,
`instance`, `transport` and `options`. The gateway checks this array when it reads
its command line. It refuses the whole flag when the array is malformed or repeats
a kind and instance pair. The gateway then does not start: no driver runs, and
there is no runtime list that could show the duplicate.

When the flag is accepted, the gateway refuses single instances and starts the
others in these cases:

- another flag already configures the kind and instance pair; that instance stays;
- the factory refuses the configuration;
- two instances claim one transport and one of the claims is `exclusive`; both are
  refused.

A refused instance stays visible in the
[runtime list](../api/mcp.md#g5-runtime-lifecycle-mcp-contract-d4) as `FAILED`
with the reason `CONFIG_INVALID`.

The runtime list names an entry by its `driver_id`, not by its kind and instance:

- An entry of `-host-instances`, accepted or refused, has the `driver_id`
  `host.instance.<digest>`. The digest is the lowercase SHA-256 of the compact JSON
  array `["<kind>","<instance>"]`, as Go encodes it.
- An instance of another flag keeps the `driver_id` of that flag, for example
  `modbus.sunspec`.

When `-host-instances` repeats the pair of another flag, the list thus shows two
entries with different identifiers: the refused one under `host.instance.<digest>`,
and the instance that stays under its own `driver_id`.

The flags of the Matter output are the one exception, because their instance also has
an identifier of the form `host.instance.<digest>`. When `-host-instances` declares
the same pair, the declared instance takes precedence and the list shows one entry.

### Another host

Any program can host the same drivers. `host.Open(ctx, cfg, factories...)` opens
a `Site`, `Start` starts the instances, `Tree()` gives the reads and calls that
the gateway serves, and `Close` ends them. The host needs no code of a protocol.
A driver works the same with one factory or with all of them.

## Hook surfaces

The registry of the gateway admits
[hook declarations](northbound-output-hook.md#hook-admission) on a driver
descriptor. A declared name resolves to a surface of the host:

| Hook | Surface |
| --- | --- |
| `semantic` | `Runtime()`: the runtime that the driver publishes through. It is not a second publication hub |
| `mcp` | `Namespaces(ctx)`: the namespaces that the MCP tools and GraphQL read |
| `setup` | `Dispatch(ctx, key, input)`: one native method on an instance or transport node. A device node is refused before the method is prepared |
| `portal` | `Publish`, `Withdraw` and `Snapshot` of the Portal contributions of one driver generation. It is bound when the gateway has a Portal contribution registry |
| `evidence` | `Read(ctx, key)`: one native value of the host tree |

`bindGatewayDriverHooks` in
[`cmd/gateway/gateway_driver_hooks.go`](https://github.com/Project-Helianthus/helianthus-gateway/blob/main/cmd/gateway/gateway_driver_hooks.go)
builds these surfaces. `BindHookSurfaces` refuses `output`, an unknown name and a
surface that answers to another name, and then keeps the previous surfaces.
`ResolveHook` returns a surface only for a name that the driver declared. The
descriptors that the gateway registers today declare no hook: a hosted driver
reaches the same runtime and tree through its session.

## The Portal page of a driver

A factory can describe a Portal page for its instances with one more method:

```go
PortalContribution(driver.InstanceKey) ([]byte, error)
```

The result is a JSON document of the contract
`helianthus.gateway.portal-contribution/v1`. It names groups, views, fields,
actions and native diagnostics; it carries no code, address or route. While an
instance is `RUNNING` or `DEGRADED`, the gateway publishes its page. It withdraws
the page when the instance stops. The [Portal page](../api/portal.md#driver-contributions)
describes what a contribution can show.

The eBUS driver describes its register Explorer and standard-service pages in
this way, and the Modbus driver describes its instance pages. Pairing an eeBUS
partner is a page of the Portal that calls the methods of the namespace
`eebusreg`.
