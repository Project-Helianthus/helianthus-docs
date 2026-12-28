# API pages

This index lists every page under `api/`: the application interfaces of the
gateway and its companions.

A page that was renamed to a lowercase kebab-case file name shows its status
from the closed set implemented, accepted contract, candidate, historical and
unknown. The status repeats the page's own statement; the [status
table](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/architecture/page-status.json) quotes that statement for each renamed
page. Other pages keep the status statements in their own text.

## `api/`

- [driver-runtime-v1.md](driver-runtime-v1.md)
- [ebus-local-responder.md](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/api/ebus-local-responder.md)
- [eebus-northbound-integrator-reference.md](https://github.com/Project-Helianthus/helianthus-docs-eebus/blob/main/api/eebus-northbound-integrator-reference.md)
- [eebus-operator-admin.md](https://github.com/Project-Helianthus/helianthus-docs-eebus/blob/main/api/eebus-operator-admin.md)
- [graphql.md](graphql.md)
- [mcp.md](mcp.md)
- [modbus-multi-endpoint-runtime.md](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/977614c944cd685bef75b5b12148e1110ed7653a/api/modbus-multi-endpoint-runtime.md)
- [modbus-v1-addon-runtime.md](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/977614c944cd685bef75b5b12148e1110ed7653a/api/modbus-v1-addon-runtime.md)
- [modbus-v1-mcp.md](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/977614c944cd685bef75b5b12148e1110ed7653a/api/modbus-v1-mcp.md)
- [portal.md](portal.md)
- [semantic-graph-read.md](semantic-graph-read.md)
- [semantic-operation-route.md](semantic-operation-route.md)
- [semantic-snapshot-read.md](semantic-snapshot-read.md)
- [source-selection-migration.md](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/api/source-selection-migration.md)
- [vaillant-regulator-capability-v1.md](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/api/vaillant-regulator-capability-v1.md)
- [watch-summary.md](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/api/watch-summary.md)

## Semantic contract

The semantic contract has no site of its own. Its pages are in
`helianthus-docs-semantic`:

- [Kernel](https://github.com/Project-Helianthus/helianthus-docs-semantic/blob/main/api/v1/kernel.md): facts, sources, quality, time and publication
- [Graph](https://github.com/Project-Helianthus/helianthus-docs-semantic/blob/main/api/v1/graph.md): resources, relations, planes, lenses and reads
- [Driver contract](https://github.com/Project-Helianthus/helianthus-docs-semantic/blob/main/api/v1/driver-contract.md): what a driver implements and what a host gives it
- [Packs](https://github.com/Project-Helianthus/helianthus-docs-semantic/tree/main/api/v1/packs): the values, units and operations of each group of equipment
- [Targets](https://github.com/Project-Helianthus/helianthus-docs-semantic/tree/main/api/v1/targets): the mapping rows of Matter and eeBUS

## Metrics

The metric names, labels and units that the gateway exports are in
[prometheus-semantic-coverage.md](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/deployment/prometheus-semantic-coverage.md).
