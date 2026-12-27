# Northbound output hook

Status: implemented in the gateway. The admission rule is `admitHooks` of
[`internal/runtimecontrol/registry.go`](https://github.com/Project-Helianthus/helianthus-gateway/blob/main/internal/runtimecontrol/registry.go).
The page is tracked by
[docs issue #1222](https://github.com/Project-Helianthus/helianthus-docs-ebus/issues/1222).

## Authority

The [runtime driver lifecycle](runtime-driver-lifecycle.md) owns registration,
start and stop. Health is the snapshot in the
[G5 runtime lifecycle MCP contract](../api/mcp.md#g5-runtime-lifecycle-mcp-contract-d4).
**Proven** means a fact
stated by those public contracts or by the merged gateway code: an empty hook
list is a valid registration, the reserved names are admitted at version `1`,
start and stop belong to the driver manager, and health is that manager's
snapshot. **Hypothesis** names nothing on this page. **Unknown** names what a
controller or a partner device does with a published output. Qualification of a
device family stays a separate record.

The runtime driver lifecycle owns the admission of the reserved hook names. This
page owns one name only: for the hook spelling `output`, this page takes
precedence over that rule. The runtime driver lifecycle names this page as the
owner of `output`. For every other hook name, that rule stands unchanged.

## Hook admission

A northbound descriptor may register the hook spelling `output`. It is then the
single name on the hook list of that descriptor, declared once. An empty hook
list remains a valid registration.

The `output` declaration carries hook version `1`, the only supported
version. An `output` declaration with no version or with any other version
fails as an unsupported version.

The hook spelling `output` is accepted only on a northbound descriptor.
Declaring `output` on a descriptor that is not northbound is refused.

The reserved names `mcp`, `setup`, `portal`, `semantic` and `evidence` are
admitted once each at version `1`, on every direction and in any combination.
`output` beside a reserved name fails as unimplemented, and `output` declared
twice fails as a duplicate. Any name that is neither `output` nor one of those
reserved names fails as unknown. A refused hook list admits nothing and leaves
the previous registry and its last-known-good state unchanged.

Registering that descriptor does not by itself publish a fact.

| Declared hook list | Result |
| --- | --- |
| Empty | Registers on `southbound`, `northbound` and `both` |
| Reserved names, each once at version `1` | Registers on every direction |
| A reserved name at another version | `ErrUnsupportedHookVersion` |
| A reserved name twice | `ErrDuplicateHook` |
| One `output` at version `1` on `northbound` | Registers |
| `output` on `southbound` or `both` | `ErrHookDirection` |
| `output` with no version or another version | `ErrUnsupportedHookVersion` |
| `output` twice | `ErrDuplicateHook` |
| `output` beside a reserved name | `ErrHookUnimplemented` |
| Any other name | `ErrUnknownHook` |

## Lifecycle and health

Start and stop are the existing driver-manager lifecycle. A disabled
descriptor does not start.

Health is read from the existing driver-manager snapshot. Its health
indicators are observed state, reason and the safety-quarantine flag. They are
members of the closed driver object in the
[MCP read data](../api/mcp.md#read-and-mutation-data), which keeps every
member that contract lists; this page defines no reduced object. That
snapshot remains the health read on the
existing MCP driver object. There is no lifecycle GraphQL API and no second
health API.

## Outputs

An output is a driver that reads SemReg and serves it to another system. It
implements `SemanticOutput` of
[`semreg/v1/driver`](https://github.com/Project-Helianthus/helianthus-semreg/blob/main/semreg/v1/driver/consumer.go):
`StartOutput(ctx, SemanticInput, ScopedOperations)`, or reads the same semantic
input of its session. It takes its semantic data from SemReg only. A change that
a partner asks for is a SemReg operation through `ScopedOperations`; it goes to
the owner of the setting.

The gateway hosts two outputs. Both run in the gateway process as instances of
their driver, and the host plans, starts, recovers and stops them. The gateway
holds no mapping, target table or feed for either.

| Output | Driver | Serves | Build |
| --- | --- | --- | --- |
| eeBUS | `eebusreg`, instance `eebus.primary` | SemReg resources to a paired eeBUS partner, on the same node that reads the partner | Every gateway build |
| Matter | `matter`, the bridge of `helianthus-matterreg` | SemReg resources to a Matter controller | Builds without the tag `nomatter` |

### What an output shows

- Everything its target can represent is shown. A resource or value that the
  target cannot represent, or that lacks a value the target requires, is not
  announced, and the driver reports the loss.
- The Matter bridge publishes an element when its target transforms it and
  [`publication/exclusions.json`](https://github.com/Project-Helianthus/helianthus-matterreg/blob/main/publication/exclusions.json)
  does not name it. The committed list is empty.
- An output reads one cut of SemReg and then follows each commit. A cut that
  could not be read changes nothing that is already shown.
- A served resource is withdrawn when SemReg withdraws it. A later return gives it
  the same entity address or endpoint number again.
- Nothing is served after the instance stops.

### eeBUS

One node reads a partner and serves it. Pairing, selecting and removing a partner
are methods of the driver namespace `eebusreg`; the gateway adds no pairing
logic of its own.

| Event | Values that SemReg holds from the partner |
| --- | --- |
| The connection ends | They stay listed with their last value and are marked stale |
| The trust in the partner is removed | They are withdrawn; the values of other partners stay |

A complete cut that no longer holds a resource withdraws its entity from the
node. A partial cut withdraws nothing that it omits, because the asset is only
missing from that cut. When the instance stops, the output ends and the node
closes.

The mapping of each value, the use cases and the native names are in
[helianthus-docs-eebus](https://github.com/Project-Helianthus/helianthus-docs-eebus).

### Matter

The bridge is a Matter aggregator that runs in the gateway process. The gateway
build decides whether it exists:

| Build | Matter |
| --- | --- |
| Standalone gateway (default build, `!nomatter`) | Contains the bridge |
| Official Home Assistant add-on (`-tags nomatter`) | Contains no Matter code: neither `helianthus-matterreg` nor the Matter stack is in its dependency closure. It exposes the equipment to Home Assistant only |
| Development add-on image, selected separately with `GATEWAY_TAGS=default` | Contains the bridge. It is never an official release image |

In a build that contains the bridge, the saved Portal choice
`output_bindings.matter` decides at startup whether the driver is registered.
While no choice is saved, the flag `-matter-library-enabled` decides; its default
is false. A configuration record that exists but did not load keeps the bridge
off. A changed choice is reported as `restart_required` and applies at the next
start. An enabled bridge needs `-matter-endpoint-store`, the directory of its
fabrics and endpoint numbers; without it the instance is refused with
`CONFIG_INVALID` and the other drivers continue.

The bridge uses the test attestation chain of its software development kit. It
is a development bridge and is not certified, and a controller can warn about it
or refuse it during commissioning. The device types and their values are in
[helianthus-matterreg](https://github.com/Project-Helianthus/helianthus-matterreg).

## Boundary

This page does not restate the lens rules. Which resources and values an output
publishes is decided by the mapping of its driver, not by the gateway.
