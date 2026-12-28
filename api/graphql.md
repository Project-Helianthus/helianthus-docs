# GraphQL API

## Current Status

`cmd/gateway` serves GraphQL at two paths:

- `/graphql` for queries and mutations
- `/graphql/subscriptions` for subscriptions over WebSocket or SSE

The schema has two parts. The fields of the gateway are always there. The fields of
the drivers are built for each request from the namespaces that the running drivers
declare; see [driver namespaces](#driver-namespaces). MCP serves the same members
under the same keys; see [mcp.md](mcp.md).

**Current gateway status: Proven.** The gateway implements `/graphql/m2m/v1`
on a dedicated TLS 1.3 listener. Its current SemReg queries have the root fields
`semantic_pv_current`, `semantic_storage_current`, and `semantic_evse_current`, with
the operation names `SemanticPVCurrent`, `SemanticStorageCurrent` and
`SemanticEVSECurrent`.
The listener also accepts the four graph reads `SemanticResources`,
`SemanticTraversal`, `SemanticLens` and `SemanticElementCatalog`, with the root fields
of the [semantic graph read](semantic-graph-read.md). The first three return only what
belongs to an asset of the publication allow-list. The listener takes only the fixed
documents and variables of
[the requests of the listener](../docs/platform/public-graphql-m2m-v1.md#requests-of-the-listener).
The separate canonical-PV `m2mCurrentSnapshot` schema is an unimplemented target;
the implemented route does not establish that target contract.

The listener is off by default. Gateway configuration is disabled exactly when
all five settings are empty: `m2m-graphql-listen`, `m2m-graphql-server-name`,
`m2m-graphql-server-cert`, `m2m-graphql-server-key`, and
`m2m-graphql-allowed-assets`. Any partial non-disabled configuration fails
validation; all five are required, and empty or duplicate asset entries fail.
The add-on's `m2m_graphql_enabled` option is separate from these gateway
settings; its default is Unknown here (candidate, not part of the Proven status). The listener provides server-authenticated TLS;
no client principal is derived, and retired client-certificate flags are ignored.

| Surface | Status |
| --- | --- |
| `/graphql/m2m/v1` | Implemented, default off |
| `semantic_pv_current`, `semantic_storage_current`, `semantic_evse_current` | Current SemReg queries |
| `m2mCurrentSnapshot` | Unimplemented target |
| Complete gateway settings | Required for a listener |
| Partial gateway settings | Rejected |

Sources: [handler](https://github.com/Project-Helianthus/helianthus-gateway/blob/main/m2mgraphql/handler.go),
[configuration](https://github.com/Project-Helianthus/helianthus-gateway/blob/main/config.go),
[flag bindings](https://github.com/Project-Helianthus/helianthus-gateway/blob/main/cmd/gateway/m2m_graphql_config.go),
[listener](https://github.com/Project-Helianthus/helianthus-gateway/blob/main/cmd/gateway/m2m_graphql_runtime.go).

The separate target is described in
[`docs/platform/public-graphql-m2m-v1.md`](../docs/platform/public-graphql-m2m-v1.md).

The regulator capability of the eBUS driver is the view field
`vaillant_regulator_capability`; its contract is
[`vaillant-regulator-capability-v1.md`](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/api/vaillant-regulator-capability-v1.md).

## Fields of the gateway

| Query field | Arguments | Answer |
| --- | --- | --- |
| `daemon_status`, `adapter_status` | none | `status`, `firmware_version`, `updates_available`, `initiator_address` of the gateway process and of its adapter link |
| `gateway_identity` | none | `instance_guid`; null when the gateway has none |
| `watch_summary` | none | The [register watch](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/api/watch-summary.md); never null |
| `semantic_resources`, `semantic_traversal`, `semantic_lens`, `semantic_element_catalog` | see the page | The [semantic graph reads](semantic-graph-read.md) |
| `semantic_snapshot` | `asset_ids` | The [detail of selected assets](semantic-snapshot-read.md) |

| Mutation field | Arguments | Answer |
| --- | --- | --- |
| `semantic_operation` | `input` | The result of one [semantic operation](semantic-operation-route.md) |

The four graph reads return one string of canonical JSON, the same record that the
MCP tools `semantic_v1_resources_list`, `semantic_v1_traverse`,
`semantic_v1_lens_get` and `semantic_v1_catalog_get` return. `semantic_snapshot`
returns typed objects and matches `semantic_v1_snapshot_get`. Values in these reads
are in SI units and come from every driver.

`daemon_status.initiator_address` is the configured eBUS initiator, as `0xNN`. It is
`auto` when the adapter link negotiates the initiator.

## Driver namespaces

Each driver serves its own values, methods, views and event streams in a namespace.
The gateway names no driver here: the field names come from the namespace.
`<namespace>` is `ebusreg`, `modbusreg`, `canbusreg`, `eebusreg` or, in a build that
has it, `matter`.

| Field | Root | Serves |
| --- | --- | --- |
| `tree_list(node, page_size, page_token)` | query | The entries of one node. Without `node` those of the installation root; without `page_size` all of them |
| `<namespace>_describe(key, facet)` | query | The descriptor of a value, method or stream. `facet` is `attributes`, `methods` or `streams` |
| `<namespace>_read(key)` | query | A value with its descriptor |
| `<namespace>_view_<root>(instance)` | query | A typed view that the driver declares |
| `<namespace>_call(key, input)` | mutation | A native method |
| `tree_call(method, request)` | mutation | A semantic operation |
| `<namespace>_subscribe(key, input)` | subscription | The events of a stream |

`key` is a `member_key_input` with `namespace`, `instance`, `node` and `local`, as in
`tree_list` and in the MCP tools. `input`, results and events are base64 of the bytes
that the driver defines; the eBUS methods use JSON. `tree_call` is accepted over HTTP
only from one JSON POST body.

`tree_list` returns a `tree_page` with `cut`, `node`, `entries` and `next`. An entry has
one of `node`, `attribute`, `method` or `stream`. To go one level down, pass the `ref`
of a node as `node`. Each request reads its own cut, so a page token of an earlier
request is refused once the cut has changed; without `page_size` one request reads the
whole node.

A namespace that cannot be served does not hide the others. A query that needs it gets
the error `driver namespaces are not served:` with the cause.

### A value

`<namespace>_read` returns a `tree_attribute`. Its `value` is a `tree_value`:

| Field | Meaning |
| --- | --- |
| `status` | `current`, `stale` or `absent` for a value that belongs to the cut; `live_only`, `changed` or `unavailable` otherwise |
| `encoded` | The value, base64 of the encoding that `descriptor.schema` names |
| `raw` | The native bytes, base64, when the driver holds them |
| `unit` | The native unit, when it is declared |
| `verification` | How far the value is confirmed, as the driver states it |
| `received_at`, `age`, `freshness` | When it was received, its age in nanoseconds and its freshness |
| `pinned`, `revision` | Whether the value belongs to the cut, and its revision |
| `derived`, `name` | Whether the driver computed it, and the native name of a value without a defined meaning |
| `instance` | The state of the instance when the value is not available |

A read returns what the driver holds and sends nothing on a bus. Native values keep
their native unit. The SI value of the same quantity is in SemReg.

### The eBUS view

The eBUS driver declares one view, `ebusreg_view_ebusreg_query`. The gateway
configures the instance `primary`:

```graphql
query {
  ebusreg_view_ebusreg_query(instance: "primary") {
    zones { name state { zone_room_temperature } config { operating_mode target_temp_c } }
    boiler_status { state { flow_temperature water_pressure } }
  }
}
```

The type of the view is `ebusreg_query`. Its fields are `zones`, `dhw`, `circuits`, `radio_devices`, `fm5_semantic_mode`, `fm5_interpretation`, `solar`, `cylinders`, `energy_totals`, `boiler_status`, `system`, `schedules`, `adapter_hardware_info`, `vaillant_regulator_capability`, `legacy_controller`, `bus_identification_evidence`, `bus_messages`, `bus_periodicity`, `bus_summary`, `devices`, `device`, `bus_protocol_specimens`, `watch_summary`.

- `bus_messages` and `bus_periodicity` take an optional `limit` and then return the
  newest records in retained order.
- `device(address:)` accepts a canonical or an alias address and returns one
  `ebusreg_device` or `null` for an unknown address. MCP `query.device` is an
  object with one record per address.
- Counters that can grow without bound and the epochs are decimal strings.
- Consumers read the source selection as `bus_summary.status.bus_admission`.

### Records of the eBUS view

The GraphQL type of a record has the prefix `ebusreg_`, for example `ebusreg_zone`.
MCP exposes these record fields through `query.<field>` values. The response shape
of `query.device` is described above. Units appear in brackets where applicable.
The list is that of
[`descriptors.go`](https://github.com/Project-Helianthus/helianthus-ebusreg/blob/main/driver/vaillant/output/descriptors.go).

#### System and controller

| Record | Fields |
| --- | --- |
| `system_status` | `config`, `gateway_brand`, `gateway_vendor`, `properties`, `resource_id`, `state` |
| `system_state` | `dhw_cylinder_bottom_temperature` (celsius), `dhw_cylinder_top_temperature` (celsius), `flow_temperature` (celsius), `maintenance_active`, `outdoor_temperature` (celsius), `outdoor_temperature_daily_average` (celsius), `system_off`, `water_pressure` (bar) |
| `system_config` | `adaptive_heating_curve_enabled`, `dhw_flow_temperature_setpoint_maximum` (celsius), `dhw_outdoor_bivalence_temperature_limit` (celsius), `dhw_outdoor_bivalence_temperature_limit_bound`, `heating_flow_temperature_setpoint_maximum_at_heat_pump_fault` (celsius), `heating_outdoor_alternative_temperature_limit` (celsius), `heating_outdoor_bivalence_temperature_limit` (celsius), `installer_access_code`, `installer_name`, `installer_phone_number`, `maintenance_date` (date), `room_humidity_limit_maximum` (percent) |
| `system_config_bound` | `max_c` (celsius), `min_c` (celsius), `narrowed_only`, `profile`, `reason`, `source` |
| `system_properties` | `functional_module_configuration_code`, `hydraulic_scheme_code` |

#### Zones and circuits

| Record | Fields |
| --- | --- |
| `zone` | `config`, `id`, `name`, `resource_id`, `state` |
| `zone_state` | `heating_demand_pct` (percent), `hvac_action`, `zone_room_humidity` (percent), `zone_room_temperature` (celsius), `zone_special_function_mode`, `zone_valve_position` (percent) |
| `zone_config` | `allowed_modes`, `associated_circuit`, `circuit_type`, `operating_mode`, `operation_mode_changeable`, `preset`, `quick_veto`, `quick_veto_expiry` (local date-time), `room_temperature_zone_mapping`, `source_label`, `target_temp_c` (celsius), `zone_holiday_end_clock_time` (local clock time), `zone_holiday_end_date` (date), `zone_holiday_start_clock_time` (local clock time), `zone_holiday_start_date` (date), `zone_quick_veto_time` (hours), `zone_room_temperature_setpoint_at_holiday` (celsius), `zone_room_temperature_setpoint_at_quick_veto` (celsius) |
| `circuit_status` | `circuit_type`, `config`, `has_mixer`, `index`, `managing_device`, `resource_id`, `state` |
| `circuit_state` | `calc_flow_temp_c` (celsius), `circuit_dew_point_temperature` (celsius), `circuit_flow_temperature` (celsius), `circuit_flow_temperature_setpoint` (celsius), `circuit_mixer_position` (percent), `circuit_pump_operating_time_total` (hours), `circuit_pump_start_count_total`, `circuit_pump_unknown_8`, `circuit_room_humidity` (percent), `circuit_state` |
| `circuit_config` | `circuit_cooling_enabled`, `circuit_flow_temperature_setpoint_minimum` (celsius), `circuit_heating_curve_factor` (ratio), `circuit_room_temperature_influence_mode`, `circuit_special_function_mode`, `heating_circuit_flow_temperature_setpoint_maximum` (celsius), `heating_circuit_outdoor_temperature_limit_maximum` (celsius) |
| `circuit_managing_device` | `address`, `device_id`, `role` |

#### Hot water, solar and cylinders

| Record | Fields |
| --- | --- |
| `dhw_status` | `config`, `resource_id`, `state` |
| `dhw_state` | `dhw_special_function_mode`, `dhw_temperature` (celsius), `heating_demand_pct` (percent), `overrun_active` |
| `dhw_config` | `dhw_holiday_end_date` (date), `dhw_holiday_start_date` (date), `dhw_operating_mode`, `dhw_temperature_setpoint` (celsius), `operation_mode_changeable`, `preset` |
| `solar_status` | `collector_temperature_c` (celsius), `current_yield` (raw), `function_mode`, `pump_active`, `pump_hours` (hours), `return_temperature_c` (celsius), `solar_enabled` |
| `cylinder_status` | `charge_hysteresis_c` (celsius), `charge_offset_c` (celsius), `index`, `max_setpoint_c` (celsius), `resource_id`, `temperature_c` (celsius) |

#### Boiler

| Record | Fields |
| --- | --- |
| `boiler_status` | `config`, `diagnostics`, `resource_id`, `state` |
| `boiler_state` | `boiler_state_code`, `central_heating_pump_active`, `circulation_pump_active`, `dhw_demand_active`, `dhw_target_temperature_c` (celsius), `dhw_temperature_c` (celsius), `dhw_temperature_setpoint` (celsius), `dhw_water_flow_rate` (litres/minute), `diverter_valve_position` (percent), `external_pump_active`, `fan_speed` (rpm), `fan_speed_setpoint` (rpm), `flame_active`, `flame_ionization_current` (microamperes), `flow_temperature` (celsius), `flow_temperature_setpoint` (celsius), `gas_valve_active`, `heating_switch_active`, `modulation_setpoint` (percent), `primary_circuit_flow_rate` (litres/minute), `return_temperature_c` (celsius), `storage_loading_pump_level` (percent), `water_pressure` (bar) |
| `boiler_config` | `central_heating_pump_mode`, `dhw_operating_mode`, `dhw_partial_load_power` (kW), `heating_partial_load_power` (kW), `installer_phone_number`, `maximum_dhw_flow_temperature_setpoint` (celsius), `maximum_heating_flow_temperature_setpoint` (celsius), `service_time_remaining` (hours) |
| `boiler_diagnostics` | `central_heating_operating_time` (hours), `central_heating_start_count`, `dhw_operating_time` (hours), `dhw_start_count`, `dhw_status_raw`, `fan_operating_time` (hours), `fire_control_deactivation_count`, `heating_status_raw`, `pump_operating_time` (hours), `temperature_limiter_deactivation_count` |

#### Energy

| Record | Fields |
| --- | --- |
| `energy_totals` | `catalogue_directions`, `electric`, `gas`, `solar`, `register_directions` |
| `energy_channel` | `climate`, `dhw` |
| `energy_series` | `monthly` (kWh), `monthly_meta`, `today` (kWh), `today_meta`, `yearly` (kWh), `yearly_meta` |
| `energy_point_meta` | `age_seconds` (seconds), `freshness_state`, `last_observed_utc` (UTC timestamp), `provenance`, `stale` |
| `energy_direction` | `name`, `family`, `variant`, `field`, `direction`, `period`, `source`, `usage`, `freshness`, `level`, `label`, `value_kwh` (kWh), `raw`, `scope_year`, `scope_month`, `observed_at` (UTC timestamp) |

#### Weekly programs

| Record | Fields |
| --- | --- |
| `schedule_status` | `programs` |
| `schedule_program` | `config`, `days`, `hc`, `slots_used`, `zone` |
| `schedule_day_program` | `slots`, `weekday` |
| `schedule_timer_slot` | `end_hour` (hours), `end_minute` (minutes), `start_hour` (hours), `start_minute` (minutes), `temperature_c` (celsius), `temperature_raw` (decicelsius) |
| `schedule_config` | `has_temperature`, `max_slots`, `max_temp_c` (celsius), `min_duration` (minutes), `min_temp_c` (celsius), `temp_slots`, `time_resolution` (minutes) |

#### Modules, remote controls and the adapter

| Record | Fields |
| --- | --- |
| `fm5_interpretation` | `degraded_reason`, `evidence_revision`, `mode` |
| `radio_device` | `device_class_address`, `device_connected`, `device_model`, `device_paired`, `firmware_version`, `group`, `hardware_identifier`, `instance`, `reception_strength` (count), `remote_control_address`, `room_humidity_pct` (percent), `room_temperature_c` (celsius), `slot_mode`, `zone_assignment` |
| `adapter_hardware_info` | `bootloader_checksum`, `bootloader_version`, `bus_voltage_max_dv` (decivolts), `bus_voltage_min_dv` (decivolts), `features`, `firmware_checksum`, `firmware_version`, `hardware_config`, `hardware_id`, `info_supported`, `is_ethernet`, `is_wifi`, `jumper_flags`, `jumpers`, `last_identity_query` (UTC timestamp), `last_telemetry_query` (UTC timestamp), `reset_cause`, `reset_cause_code`, `restart_count`, `supply_voltage_mv` (millivolts), `temperature_c` (celsius), `version_response_len` (bytes), `wifi_rssi_dbm` (dBm) |

#### Legacy planes

| Record | Fields |
| --- | --- |
| `legacy_controller` | `operations`, `planes` |
| `legacy_plane` | `name`, `reads` |
| `legacy_read` | `fields`, `method`, `raw_hex`, `sent`, `unresolved` |
| `legacy_field` | `circuit_roles`, `grade`, `name`, `raw_hex`, `unit`, `valid`, `value` |
| `legacy_operation` | `name`, `namespace`, `plane`, `unresolved` |

#### Devices

| Record | Fields |
| --- | --- |
| `device` | `address`, `addresses`, `device_id`, `discovery_source`, `display_name`, `energy_totals`, `hardware_version`, `mac_address`, `manufacturer`, `part_number`, `planes`, `product_family`, `product_model`, `projections`, `role`, `serial_number`, `software_version`, `verification_state` |
| `plane` | `methods`, `name` |
| `method` | `name`, `primary`, `read_only`, `response`, `secondary` |
| `response_schema` | `fields` |
| `field` | `name`, `size`, `type` |
| `projection` | `edges`, `nodes`, `plane` |
| `projection_node` | `canonical_path`, `id`, `path` |
| `projection_edge` | `from`, `id`, `to` |

#### Bus observation

| Record | Fields |
| --- | --- |
| `bus_summary` | `counters`, `last_updated_at`, `messages`, `periodicity`, `reconstructor_invalid_src_class_skipped_total`, `reconstructor_prefix_resync_skipped_total`, `status` |
| `bus_observability_status` | `bus_admission`, `capability`, `degraded`, `feature_flags`, `last_updated_at`, `publisher_cadence_sec`, `publisher_cadence_source`, `startup`, `timing_quality`, `transport_class`, `warmup` |
| `bus_observability_capability` | `active_supported`, `broadcast_supported`, `endpoint_state`, `passive_available`, `passive_reason`, `passive_state`, `passive_supported`, `tap_connected` |
| `bus_observability_warmup` | `blocker`, `completed_transactions`, `completion_mode`, `elapsed_seconds`, `required_transactions`, `state` |
| `bus_observability_startup` | `cache_epoch`, `last_updated_at`, `live_epoch`, `phase`, `reason` |
| `bus_observability_timing_quality` | `active`, `busy`, `passive`, `periodicity` |
| `bus_observability_degraded` | `active`, `reasons` |
| `bus_observability_counters` | `periodicity_budget_overflow_total`, `series_budget_overflow_total` |
| `bus_bounded_list_summary` | `capacity`, `count` |
| `observe_first_feature_flag_state` | `external_write_policy`, `last_updated_at`, `normalizations`, `observe_first_enabled`, `passive_config_direct_apply`, `passive_state_direct_apply` |
| `bus_admission` | `source_selection` |
| `bus_admission_source_selection` | `active_probe`, `automatic_retry_scheduled`, `companion_target`, `failed_source`, `last_successful_source`, `mode`, `next_action`, `outcome`, `reason`, `rejected_candidates`, `retryable`, `selected_source`, `state` |
| `bus_admission_active_probe` | `opcode`, `status`, `target` |
| `bus_admission_rejected_candidate` | `evidence_provenance`, `occupancy_state`, `reason`, `source` |
| `bus_messages_list` | `capacity`, `count`, `items`, `status` |
| `bus_message` | `family`, `frame_type`, `observed_at`, `outcome`, `request_len`, `response_len`, `scope`, `source_address`, `target_address` |
| `bus_periodicity_list` | `capacity`, `count`, `items`, `status` |
| `bus_periodicity_entry` | `family`, `last_interval`, `last_seen`, `max_interval`, `mean_interval`, `min_interval`, `primary`, `sample_count`, `secondary`, `source_bucket`, `state`, `target_bucket` |
| `bus_identification_evidence` | `count`, `decoded`, `evidence_class`, `items`, `notice`, `qualification`, `session_id` |
| `bus_identification_evidence_item` | `address`, `captured_at`, `request_hex`, `response_hex`, `sequence`, `session_id` |
| `bus_protocol_specimen` | `count`, `family`, `first_seen_at`, `frame_type`, `last_seen_at`, `outcome`, `request_hex`, `request_len`, `response_hex`, `response_len`, `source`, `target` |

#### Register watch

| Record | Fields |
| --- | --- |
| `watch_summary` | `activation_counts`, `degraded`, `direct_apply_eligibility_classes`, `freshness_classes`, `inventory`, `last_updated_at` |
| `watch_summary_inventory` | `evictable_entries`, `pin_classes`, `pinned_entries`, `state_classes`, `static_pinned_footprint`, `total_entries`, `write_confirm_pinned_active` |
| `watch_summary_activation_counts` | `active_keys`, `catalog_descriptors`, `source_classes` |
| `watch_summary_class_count` | `class`, `count` |
| `watch_summary_degraded` | `active`, `compactor_degraded`, `pinned_budget_degraded`, `reasons`, `shadowing_enabled` |

Three of these records state how far a value is confirmed. `legacy_field` has `grade`
beside `raw_hex` and `unit`. `energy_direction` has `level` beside `raw` and
`value_kwh`. `legacy_read` has the whole reply in `raw_hex` and the open question in
`unresolved`.

### Registers and catalogue values

Below its transport node the eBUS driver has one node for each device. A register that
the driver reads and whose unit is known is a value of a point node of its device
class. Its `local` is the register name, `unit` its native unit, `raw` its bytes and
`channel` in the descriptor its instance number.

| Device class | Node kind | Examples of names |
| --- | --- | --- |
| Controller | `native.device.controller` | `differential_control_sensor_1_temperature`, `ventilation_fan_speed_limit_maximum_at_day` |
| Boiler | `native.device.boiler` | `central_heating_operating_time`, `dhw_operating_time` |
| Heat pump | `native.device.heat_pump` | `environmental_power`, `compressor_dhw_start_count` |
| Heat pump interface unit | `native.device.heat_pump_interface_unit` | `compressor_speed`, `electrical_input_power` |

A ventilation system has no class of its own: its registers are controller registers
whose names begin with `ventilation_`.

These methods belong to the device node. They are called with `ebusreg_call` or with
the MCP tool `driver_method_call`:

| Method | Answer |
| --- | --- |
| `retained_registers` | Every register that the driver holds for the device: `Name`, `Selector`, `Raw`, `Native`, `SI`, `Level`, `ReceivedAt` and `age_ns`. `Level` is the grade of the interpretation. The optional input filters by `group`, `instance` and `name` |
| `decode_vaillant_catalogue` | The catalogue interpretation of a reply: `found`, `raw`, `decode` with its `grade`, and `reason` when it gives no value |
| `vendor_observations` | The retained observations of a device of another maker |
| `set_circulation_pump`, `set_diverter_valve`, `set_heating_pump`, `set_accessory_relays`, `set_io_expander` | Write one heat pump output |
| `set_module_outputs`, `set_module_mixer` | Write the outputs of a function module |

The names, selectors and evidence of the registers are in
[helianthus-docs-ebus](https://github.com/Project-Helianthus/helianthus-docs-ebus/tree/main/protocols/vaillant).

### Calling a method

`<namespace>_call` returns a `tree_method_result`. `native` is base64 of the result of
the method; `error` says that the call itself failed. For a semantic operation the
result has `status`, `kernel_outcome`, `delivery`, `acknowledgement`,
`readback_relation`, `reason` and `compound_execution`.

```graphql
mutation Call($key: member_key_input!, $input: String) {
  ebusreg_call(key: $key, input: $input) { native error }
}
```

[Methods of the eBUS driver](mcp.md#methods-of-the-ebus-driver) lists the methods with
their arguments. The accepted setting keys, their bounds and the write authority are in
[config-setter-mutation-surface.md](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/architecture/config-setter-mutation-surface.md).

### Subscriptions

`<namespace>_subscribe` returns a `tree_stream_event`; `native` is base64 of one event.
The eBUS driver declares these streams on its instance node:

| Stream | Event |
| --- | --- |
| `broadcast` | A broadcast frame with `source`, `target`, `primary`, `secondary` and `data`. The optional input filters by `primary` and `secondary` |
| `zone_update`, `dhw_update`, `energy_update`, `boiler_status_update`, `radio_devices_update` | The changed record, with the field names of the view |
| `explorer_scan_progress` | The progress of a register scan |

```graphql
subscription Changes($key: member_key_input!) {
  ebusreg_subscribe(key: $key) { native }
}
# $key.local is one of: broadcast, zone_update, dhw_update, energy_update,
# boiler_status_update, radio_devices_update, explorer_scan_progress
```

- **WebSocket**: the subprotocols `graphql-transport-ws` and `graphql-ws`.
- **SSE**: a request with `Accept: text/event-stream` or `?sse=1`, as GET query
  parameters or a POST JSON body.

A subscription continues with the next generation of the driver. It ends with an error
when that generation declares another schema for the stream.

## Semantic Startup Runtime Contract

The eBUS driver distinguishes cache bootstrap from live updates during startup. The
state is in `bus_summary` of the [eBUS view](#the-ebus-view).

- `bus_summary.status.startup { phase cache_epoch live_epoch reason }` exposes the
  machine-readable startup readiness surface used by proof-mode orchestration
  and Portal parity. Portal parity covers `phase`, `cache_epoch` and
  `live_epoch` as frozen in the [Portal contract](./portal.md). That contract
  does not list `reason`; the Portal bus observability body serves the same
  startup block, so it carries `reason` when one applies and omits it otherwise.
- `cache_epoch` and `live_epoch` are non-null decimal strings (for example
  `"0"`), and `last_updated_at` is a nullable timestamp string.
- `reason` (nullable `String`) is additive. It is
  `no_supported_heat_source_path` while the semantic poller has no supported
  heat-source data path: no B524 root and no boiler-class heat source, while
  the inventory holds a heat-pump-class identity, and the process has not
  discovered a root before and the product catalog classifies no inventory
  identity as a controller. Otherwise it is null, so existing outputs are
  unchanged. The phase is unchanged by the reason; with the
  reason set, the boot-live timeout still moves the phase to `DEGRADED`. See
  [Startup reason](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/architecture/startup-semantic-fsm.md#startup-reason-without-a-supported-heat-source-data-path).
- Cache-backed semantic payload may be published first and treated as stale bootstrap data.
- Runtime transitions through startup phases (`BOOT_INIT` → `CACHE_LOADED_STALE` → `LIVE_WARMUP` → `LIVE_READY`, with `DEGRADED` timeout fallback).
- If `-boot-live-timeout` elapses before `LIVE_READY`, runtime enters `DEGRADED` until live epochs recover.
- Successful `ebusd-tcp` fallback hydration from `grab result all` (zones/DHW) is classified as live runtime data.
- Energy broadcast updates do not advance startup live epochs and cannot promote phase readiness by themselves.
- **Hypothesis — candidate readiness contract.** Provenance is not published.
  `LIVE_READY` requires `live_epoch >= 2`, a live observation for every published
  domain (zones, DHW, boiler status, circuits, and radio devices), and at least
  one live observation across those five domains, regardless of publication.
  System and energy are outside the predicate; energy-only updates do not
  satisfy it. The first live update returns `LIVE_WARMUP`; subsequent live
  updates evaluate the predicate. Actual device readiness remains **Unknown**
  without qualification. See [Live readiness](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/architecture/startup-semantic-fsm.md#live-readiness).
- Persistent semantic preload is read from `-semantic-cache-path` and loaded as stale (`CACHE_LOADED_STALE`) when valid.
- Zone visibility is hysteresis-based: `N_miss` consecutive misses before removal and `N_hit` consecutive hits before re-introduction (`-semantic-zone-presence-miss-threshold`, `-semantic-zone-presence-hit-threshold`).
- Transient single-miss/single-hit alternation keeps zones stable and avoids entity flapping.
- Zone/DHW semantic publication uses non-destructive incremental merge: failed attempted fields retain last-known values instead of being wiped by partial snapshots.
- Freshness is tracked per merged field in runtime state; GraphQL currently exposes merged values and startup phase/state contracts.
- DHW retains last-known values during cache-only/transient gaps until `-semantic-dhw-stale-ttl` is exceeded, then `dhw` is explicitly cleared.

Example startup-readiness query:

```graphql
query {
  ebusreg_view_ebusreg_query(instance: "primary") {
    bus_summary {
      status {
        startup {
          phase
          cache_epoch
          live_epoch
          reason
        }
      }
    }
  }
}
```

Authoritative startup FSM and transition details are documented in [`architecture/startup-semantic-fsm.md`](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/architecture/startup-semantic-fsm.md).
Zone lifecycle details are documented in [`architecture/zone-presence-fsm.md`](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/architecture/zone-presence-fsm.md).
DHW lifecycle details are documented in [`architecture/dhw-freshness-fsm.md`](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/architecture/dhw-freshness-fsm.md).
Structural family/instance discovery rules are documented in [`../architecture/semantic-structure-discovery.md`](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/architecture/semantic-structure-discovery.md) and [`../architecture/b524-structural-decisions.md`](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/architecture/b524-structural-decisions.md).

## Devices and projections of the eBUS registry

Vocabulary: `plane`, `planes` and `projections` on this page name registry planes, the
per-device views of the eBUS registry, and registry projections, the plane-scoped
graphs of one device. They are native registry views, not a plane, a lens or a target
projection of the
[common semantic contract](https://github.com/Project-Helianthus/helianthus-docs-semantic/blob/main/api/v1/graph.md).

Address semantics:

- `address` is the canonical primary eBUS address for the physical device node.
- `addresses` contains canonical + alias faces observed for that same device.
- `device(address:)` accepts either the canonical address or any alias address from `addresses`.
- Explicit topology alias evidence (source/target or canonical-companion) MAY group
  faces, but it does not create or prove a cross-address stable identity.
  A cross-address identity merge is permitted only when the exact normalized
  `(manufacturer, device_id, serial_number)` triple matches. A shared manufacturer
  + serial number or manufacturer + MAC address MUST NOT merge independent faces,
  and a differing `device_id` cannot satisfy that exact triple. `device_id` remains
  exported as model/provider metadata for the canonical entry. Before that exact
  comparison, fixed-width native `device_id` decoding removes only terminal NUL
  (`0x00`) and ASCII-space (`0x20`) padding; the registry separately trims outer
  Unicode whitespace and folds case for all three members while preserving
  internal punctuation. `VR_71` and `VR71` therefore remain distinct; a GraphQL
  selector, display label, or product code does not create identity equivalence.
  The canonical machine-readable companion is the public
  schema-v2 [qualified-identity policy](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/architecture/regulator-qualified-identity-policy.json);
  this API page retains its explanatory consumer contract.

### Schema snapshots of the registry

The builder of the gateway keeps a model of the registry for the
[projection snapshot endpoint](#projection-snapshot-endpoint):

- **Registry-driven types**: devices, planes, and methods are enumerated from the registry; each method includes frame primary/secondary bytes and a **response schema** (fields + data types) selected via the schema selector for the device’s address/hardware version.
- **Projections in snapshots**: projection graphs are included in each schema snapshot (`device.projections`) alongside planes and methods.
- **Projection validation**: projections are validated during schema build; invalid projection graphs fail the build and surface a schema error.
- **Rebuild on registry change**: `Start(ctx)` performs an initial build and listens on a `changes` channel; each signal triggers a rebuild. If no channel is provided, callers can trigger rebuilds via `Rebuild()`.
- **Graceful channel close**: if the `changes` channel is closed, the builder stops listening instead of spinning rebuilds.
- **Revisioned snapshots**: each successful rebuild increments a revision counter; `Schema()` returns a deep-copied snapshot to keep callers insulated from concurrent rebuilds.

### Projection Notes

- **projection_node.id** derives from the canonical Service path for the node (stable across projections).
- **projection_edge.from/to** refer to node IDs within the same projection.
- **path / canonical_path format**: `Plane:/segment@value/segment@value/...` where `plane` is the projection plane name and each segment may include an `@`-qualified locator. `canonical_path` always uses `Service` as the plane.

### Projections API

Projections are plane-scoped graphs attached to each device. The API exposes:

- **planes**: `projection.plane` identifies the view (e.g., `Service`, `Observability`, `Debug`).
- **nodes**: `projection.nodes` is the list of graph nodes; `path` is plane-local for display, while `canonical_path` anchors identity in the `Service` plane.
- **edges**: `projection.edges` connects nodes within the same plane; `from` and `to` are node IDs.
- **canonical paths**: `projection_node.id` is derived from the `canonical_path`, so the same node ID appears across planes when they represent the same canonical entity in a snapshot.

#### Example query

```graphql
query ProjectionBrowserProjections($address: Int!) {
  ebusreg_view_ebusreg_query(instance: "primary") {
    device(address: $address) {
      address
      addresses
      manufacturer
      device_id
      projections {
        plane
        nodes { id path canonical_path }
        edges { id from to }
      }
    }
  }
}
```

### Projection Snapshot Endpoint

The gateway exposes a lightweight HTTP endpoint to fetch a single projection graph from the latest schema snapshot (outside GraphQL). The default path is `/snapshot` and can be configured via `-snapshot-path`.

**Request**

- Method: `GET`
- Query params:
  - `address` (required): device address as decimal or hex (e.g., `16` or `0x10`)
  - `plane` (required): projection plane name (e.g., `Service`, `Observability`, `Debug`)

#### Example request

```
GET /snapshot?address=0x10&plane=Observability
Accept: application/json
```

#### Example response

```json
{
  "address": 16,
  "plane": "Observability",
  "nodes": [
    {
      "id": "Service:/ebus/addr@16/device@synthetic-family",
      "path": "Observability:/ebus/addr@16/device@synthetic-family",
      "canonical_path": "Service:/ebus/addr@16/device@synthetic-family"
    },
    {
      "id": "Service:/ebus/addr@16/device@synthetic-family/method@get_operational_data",
      "path": "Observability:/ebus/addr@16/device@synthetic-family/method@get_operational_data",
      "canonical_path": "Service:/ebus/addr@16/device@synthetic-family/method@get_operational_data"
    }
  ],
  "edges": [
    {
      "id": "Observability:Service:/ebus/addr@16/device@synthetic-family->Service:/ebus/addr@16/device@synthetic-family/method@get_operational_data",
      "from": "Service:/ebus/addr@16/device@synthetic-family",
      "to": "Service:/ebus/addr@16/device@synthetic-family/method@get_operational_data"
    }
  ]
}
```

### Projection Browser (`/ui`)

The projection browser is a read-only page at `/ui`. It reads the `devices` of the eBUS
view and shows the device list, the plane picker, the graph and the node details. The
plane picker shows `Service`, `Observability`, `Debug` and `Virtual` first, then any
other plane of the device. The [Portal](portal.md) is a separate page.

## Types of the eBUS view

The types below are those that the merged driver declares. The
[record tables](#records-of-the-ebus-view) list every other record.

### Types (Current)

```graphql
type ebusreg_device {
  address: Int!
  addresses: [Int!]!
  device_id: String!
  discovery_source: String
  verification_state: String
  display_name: String
  energy_totals: ebusreg_energy_totals
  hardware_version: String!
  mac_address: String
  manufacturer: String!
  part_number: String
  planes: [ebusreg_plane!]!
  product_family: String
  product_model: String
  projections: [ebusreg_projection!]!
  role: String
  serial_number: String
  software_version: String!
}

type ebusreg_plane {
  methods: [ebusreg_method!]!
  name: String!
}

type ebusreg_method {
  name: String!
  primary: Int!
  read_only: Boolean!
  response: ebusreg_response_schema!
  secondary: Int!
}

type ebusreg_response_schema {
  fields: [ebusreg_field!]!
}

type ebusreg_field {
  name: String!
  size: Int!
  type: String!
}

type ebusreg_projection {
  edges: [ebusreg_projection_edge!]!
  nodes: [ebusreg_projection_node!]!
  plane: String!
}

type ebusreg_projection_node {
  canonical_path: String!
  id: String!
  path: String!
}

type ebusreg_projection_edge {
  from: String!
  id: String!
  to: String!
}

type ebusreg_zone_state {
  heating_demand_pct: Float
  hvac_action: String!
  zone_room_humidity: Float
  zone_room_temperature: Float
  zone_special_function_mode: String!
  zone_valve_position: Float
}

type ebusreg_energy_channel {
  climate: ebusreg_energy_series!
  dhw: ebusreg_energy_series!
}

type ebusreg_energy_series {
  monthly: [Float!]
  monthly_meta: [ebusreg_energy_point_meta!]
  today: Float!
  today_meta: ebusreg_energy_point_meta!
  yearly: [Float!]
  yearly_meta: [ebusreg_energy_point_meta!]
}

type ebusreg_circuit_managing_device {
  address: Int
  device_id: String
  role: String!   # REGULATOR, FUNCTION_MODULE or UNKNOWN
}

type ebusreg_system_state {
  dhw_cylinder_bottom_temperature: Float
  dhw_cylinder_top_temperature: Float
  flow_temperature: Float
  maintenance_active: Boolean
  outdoor_temperature: Float
  outdoor_temperature_daily_average: Float
  system_off: Boolean
  water_pressure: Float
}

type ebusreg_system_config {
  adaptive_heating_curve_enabled: Boolean
  dhw_flow_temperature_setpoint_maximum: Float
  dhw_outdoor_bivalence_temperature_limit: Float
  dhw_outdoor_bivalence_temperature_limit_bound: ebusreg_system_config_bound
  heating_flow_temperature_setpoint_maximum_at_heat_pump_fault: Float
  heating_outdoor_alternative_temperature_limit: Float
  heating_outdoor_bivalence_temperature_limit: Float
  installer_access_code: Int
  installer_name: String
  installer_phone_number: String
  maintenance_date: String
  room_humidity_limit_maximum: Int
}

# The active write bound of the setter key dhw_outdoor_bivalence_temperature_limit.
type ebusreg_system_config_bound {
  max_c: Float!
  min_c: Float!
  narrowed_only: Boolean!
  profile: String!   # empty unless the source is "controller_profile"
  reason: String!    # empty unless the source is "unmatched_policy"
  source: String!    # "controller_profile" or "unmatched_policy"
}

type ebusreg_system_properties {
  functional_module_configuration_code: Int
  hydraulic_scheme_code: Int
}
```

The boiler records combine two native sources. Most fields come from the B509 registers of
the boiler; a small set comes from the B524 values that the controller mirrors. The sources
are in the
[boiler register map](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/protocols/vaillant/ebus-vaillant-b509-boiler-register-map.md).

### Current Device Face Discovery Provenance

**Conclusion: Proven.**

The current gateway schema exposes the nullable snake_case fields
`ebusreg_device.discovery_source` and `ebusreg_device.verification_state`. They are independent
label dimensions. Valid non-null values are the Cartesian product of the
separately allowed source and state sets; no source label determines or
restricts the state label.

The label contract was accepted at reviewed gateway HEAD
`77b898633672e123a05d39a3cf46398cce2d72ab`. The reviewed and merge tree is
identical at `bb8f59fed4be68104d8ab206f55f7f32ea33e031`; the accepted squash
merge on gateway `main` is `f5cd9c51c60bdf422e8fc1b5690fbde52a393be3`; and the
accepted registry dependency is `e24532a50caa00c113751b98b88239e045d731e8`.
The eBUS driver serves the two fields today.

Allowed `discovery_source` labels:

| label |
|---|
| `static_seed` |
| `passive_observed` |
| `active_confirmed` |

Allowed `verification_state` labels:

| label |
|---|
| `candidate` |
| `corroborated_pending` |
| `identity_confirmed` |

**Open difference.** For the second state the merged driver writes `corroborated`, over
GraphQL and MCP. The accepted contract above and the
[acceptance page](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/architecture/atr/07-live-validation-acceptance.md)
say `corroborated_pending`; the
[address table model](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/architecture/atr/01-address-table-model.md)
says `corroborated`. Which label is final is not decided. Until then a client must expect
`corroborated` from the gateway.

When a registry device has no address-slot record for the selected face, both
fields resolve to GraphQL `null`. `null` is the absence representation, not a
fourth source or verification label. A slotless entry remains visible through
`devices` and `device(address:)`; the absence of provenance does not invalidate
its canonical identity or address fields. This matches MCP, where both
snake-case provenance members are `null` for the same slotless condition.

Typical initial combinations are examples, not an exhaustive pairing rule:

| `discovery_source` | `verification_state` |
|---|---|
| `static_seed` | `candidate` |
| `passive_observed` | `corroborated_pending` |
| `active_confirmed` | `identity_confirmed` |

The accepted registry rule requires `discovery_source` to preserve the original
native discovery source. Verification advancement MUST NOT rewrite
`static_seed` or `passive_observed` to `active_confirmed`. Retained
`static_seed` / `identity_confirmed` and `passive_observed` / `identity_confirmed`
forms are valid. Invalid labels remain rejected.

`devices` selects the face at each device's canonical primary `address`.
`device(address:)`
accepts a canonical address or an alias address and projects that queried
canonical or alias face's discovery provenance. In either selection, the
returned device identity remains canonical and `address` remains the canonical
primary address. `device(address:)` returns `null` for an unknown address.

```graphql
type ebusreg_query {
  devices: [ebusreg_device!]!
  device(address: Int): ebusreg_device
}
```

A request without `address`, or with an address outside 0 to 255, is refused.

Topology alias grouping, qualified cross-address identity, native observation,
and per-face discovery provenance are distinct records. Topology grouping does
not prove identity; only the documented qualified identity rule may establish a
cross-address identity. A discovery source or verification state does not prove
a supported device, current qualification, stable cross-address identity, or
live behavior.

### FM5 Interpretation Verdict

**Status:** Served by the eBUS driver, with the open differences below.

The contract of the verdict, the same over MCP and GraphQL:

```graphql
type query {
  fm5_interpretation: fm5_interpretation
}

type fm5_interpretation {
  mode: fm5_semantic_mode!
  degraded_reason: fm5_semantic_degraded_reason
  evidence_revision: String!
}

enum fm5_semantic_mode {
  INTERPRETED
  GPIO_ONLY
  ABSENT
}

enum fm5_semantic_degraded_reason {
  CONTROLLER_UNREACHABLE
  CONFIGURATION_UNAVAILABLE
  CONFIGURATION_NOT_INTERPRETABLE
  SOLAR_ACQUISITION_FAILED
  CYLINDER_ACQUISITION_FAILED
  EVIDENCE_STALE
  INCOHERENT_ACQUISITION
}
```

`fm5_interpretation` is nullable until the first coherent structural
classification. A null value is the only bootstrap/unavailable
representation and must not synthesize `GPIO_ONLY` or `ABSENT`. Once a verdict
exists, only `mode` and `evidence_revision` are non-null. `degraded_reason`
remains nullable and is null for healthy `INTERPRETED` and fresh coherent
`ABSENT`. A degraded verdict carries one closed reason; `GPIO_ONLY` requires
fresh coherent structural evidence and carries only
`CONFIGURATION_NOT_INTERPRETABLE`.

`mode` is the last coherent structural classification and does not change on a
transient acquisition failure. A healthy current `INTERPRETED` result and a
fresh coherent `ABSENT` result have null `degraded_reason`; a transient reason
may accompany the unchanged retained mode and marks retained values non-current.
`evidence_revision` binds all fields to one acquisition result. Existing
`fm5_semantic_mode` remains stable for current consumers but does not authorize a
client to infer degradation. The canonical shared behavior and reason
precedence are defined in
[`eebus-operator-admin.md`](https://github.com/Project-Helianthus/helianthus-docs-eebus/blob/main/api/eebus-operator-admin.md).

**Open differences.** The merged driver differs from this contract in its form, over
GraphQL and MCP. A client must expect the right column until the difference is resolved.

| Contract | Merged driver |
| --- | --- |
| `fm5_interpretation` is null before the first classification | The type is `ebusreg_fm5_interpretation!`: a record whose three fields are empty strings |
| `degraded_reason` is null when there is no reason | An empty string |
| `mode` and `degraded_reason` are enums | Both are `String!` with the same words |
| Nothing states `ABSENT` without evidence | `fm5_semantic_mode` is `ABSENT` before the first classification |

An empty `evidence_revision` therefore means that there is no verdict yet.

## Mutation Surface (Implemented)

The gateway has two kinds of mutation: the [semantic operation](semantic-operation-route.md)
and the calls of a driver namespace. For the eBUS driver:

```graphql
type mutation {
  ebusreg_call(key: member_key_input!, input: String): tree_method_result
}

type tree_method_result {
  native: String
  error: String
  status: String
  kernel_outcome: String
  delivery: String
  acknowledgement: String
  readback_relation: String
  reason: String
  compound_execution: semantic_compound_execution
}
```

The setting methods `set_system_config`, `set_boiler_config`, `set_zone_config` and
`set_circuit_config` return one JSON object in `native`. For an accepted write it is
`{"success":true,"error":null}`. For a refused write `success` is false and `error` has the
cause; `tree_method_result.error` is then null, because the call itself succeeded. The method
`invoke` checks its parameters against the signature of the device method and sends the
request through the router of the driver.

### System Config Write Bounds

The eBUS driver enforces this contract in its method `set_system_config`, over
GraphQL and MCP alike.
The contract test [`tests/test_system_config_bound_contract.py`](https://github.com/Project-Helianthus/helianthus-docs/blob/main/tests/test_system_config_bound_contract.py)
in this repository pins the documented members and examples.

The method `set_system_config` and a write through the method `invoke`
share one validation rule for the `dhw_outdoor_bivalence_temperature_limit` key (register
`GG=0x00`, `RR=0x0001`): the accepted range is not fixed, it is resolved per
controller.

The policy window equals the range the gateway accepted before profiles existed,
so v1 clients see no change, and narrowing applies only on a qualified profile
match (none is reachable until identities are acquired at discovery, gateway
[#1034][gateway-bound-discovery]).

- **Profile bound.** The range comes from the controller-profile lookup of the
  register library, keyed by the complete selector (opcode, group, instance
  byte, register) under one controller identity. A profile matches only when
  the whole identity matches exactly: device identifier, raw software value,
  raw hardware value, API version and API revision. The API version and
  revision correspond to the OP=00h system-information identifiers
  `0006h` `interface_version` and `0007h` `interface_revision`
  ([B524 system information](https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/protocols/vaillant/ebus-vaillant-b524.md)).
  The lookup uses only registry discovery/import metadata, including the
  device identifier (EID), raw software and raw hardware. Bound resolution
  performs no bus I/O or on-demand system-information identifier reads.
  Existing polling does not acquire these two identifiers. An identity
  missing any of the five values never matches a profile that recorded it.
  The register is `dhw_outdoor_bivalence_temperature_limit`
  (`OP=02h`, `GG=00h`, `II=00h`, `RR=0001h`); a profile seeded for `II=00h`
  answers no bound for any other instance. The only seeded profile is the
  `BASV0` controller family with software `0217`, hardware `8803`,
  API `1.1`, range `-20..20`
  ([profile page][basv0-profile]).
  Only the retained description bytes are **Proven**; the decoded `-20..20`
  range rests on the EXP decoding and is a **Hypothesis**. A matching
  identity identifies an observation context, not the target installation.
  Its bound remains a **Hypothesis** for that installation and may narrow
  but never widen the policy window `-20..50`. The effective
  bound is the intersection: `min = max(profile min, -20)` and
  `max = min(profile max, 50)`. An empty intersection falls back to
  `unmatched_policy` with reason `invalid_bound`. A nonempty intersection
  retains `source: controller_profile` and the matched profile identity.
  The empty-intersection fallback bound is the policy window `-20..50`.
  Widening beyond the window requires installation-qualified evidence, such
  as a description of the target installation's own selector;
  no seeded profile provides it. The BASV0 profile bound `-20..20` narrows
  the window on a qualified match. The register map's
  `-20..50` is an unqualified historical observation that names no controller
  identity, so it is not used as a profile bound. Today even the seeded
  BASV0 identity resolves to `unknown_profile`: every bound is the policy window `-20..50` with
  `source: unmatched_policy`. The `controller_profile` source can appear
  when gateway issue
  [#1034][gateway-bound-discovery]
  acquires both identifiers in the discovery path.
- **Unmatched policy.** When no profile matches (unknown identity, a controller
  without a seeded profile, an API qualifier missing from metadata, or a
  profile without a bound for this selector, or an unqualified or invalid
  profile bound), the range `-20..50` applies. A controller family whose
  profile is not seeded therefore falls under this policy until a profile is added, even when other documentation
  lists a wider catalog range for it. A write through `invoke`
  has no API qualifier
  and therefore always applies the unmatched policy.
- **Before any bus write.** A value outside the active bound is rejected
  before the first bus frame of the write is sent, with `success: false`. The
  error text names the active bound: `controller profile <identity> allows
  [min, max]` or `controller identity unmatched (<reason>): conservative policy
  bound [-20, 50] applies`. A value inside the bound is written and still
  reported as success only after the read-back matches the written value.
- **Non-finite input.** Every numeric configuration write rejects `NaN` and
  positive or negative infinity before encoding, with `success: false` and
  no bus request.
- **Other system numbers.** `room_humidity_limit_maximum`,
  `heating_outdoor_bivalence_temperature_limit`,
  `heating_flow_temperature_setpoint_maximum_at_heat_pump_fault`,
  `dhw_flow_temperature_setpoint_maximum` and `installer_access_code` keep
  their fixed ranges and carry no bound.

`ebusreg_system_config_bound` publishes `min_c`, `max_c`, and `narrowed_only`.

`ebusreg_system_config.dhw_outdoor_bivalence_temperature_limit_bound` publishes the resolved bound so a consumer can
limit its input control to it. The bound is resolved from current registry
metadata at validation and at publication; published bounds update on the
next system publication. A controller swap at the same address keeps the
registry identity until the registry metadata changes, so that identity can
be stale. `source` is `controller_profile`
(with `profile` naming the matched identity as
`<EID>/SW<sw>/HW<hw>/API<v>.<r>`) or `unmatched_policy`
(with `reason` one of `unknown_profile`, `unknown_register`,
`unqualified_bound`, `invalid_bound`). `narrowed_only: Boolean!` is true for
every profile-sourced bound and false for `unmatched_policy`; it describes
the restriction even when the numeric bound equals the policy window. Over MCP
the value `query.system` holds the same bound as
`config.dhw_outdoor_bivalence_temperature_limit_bound` with `min_c`, `max_c`, `source`, `reason`,
`profile` and boolean `narrowed_only`.
Before the first resolution, GraphQL and MCP return `null` for
`dhw_outdoor_bivalence_temperature_limit_bound`. The `reason` of a profile bound
and the `profile` of an unmatched policy are empty strings in GraphQL and MCP.

## Naming limitations

The six M2M contract artifacts are excluded because their shape differs from the emitted interface; docs-ebus#1166 tracks that unit.

Zone `target_temp_c` is provisional: which manual, effective heating or cooling selection determines its value?

[basv0-profile]:
  https://github.com/Project-Helianthus/helianthus-docs-ebus/blob/main/protocols/vaillant/ebus-vaillant-b524-basv0-profile-v1.md

[gateway-bound-discovery]:
  https://github.com/Project-Helianthus/helianthus-gateway/issues/1034
