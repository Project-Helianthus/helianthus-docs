import json
from pathlib import Path
import re

from graphql import parse, print_ast
import pytest

ROOT = Path(__file__).resolve().parents[1]
PAGES = ('api/graphql.md', 'docs/platform/public-graphql-m2m-v1.md')
FLAGS = ('listen', 'server-name', 'server-cert', 'server-key', 'allowed-assets')
# The root fields and operation names that the listener accepts.
QUERIES = ('semantic_pv_current', 'semantic_storage_current', 'semantic_evse_current',
           'SemanticPVCurrent', 'SemanticStorageCurrent', 'SemanticEVSECurrent',
           'SemanticResources', 'SemanticTraversal', 'SemanticLens', 'SemanticElementCatalog')
RETIRED_QUERIES = ('semanticPVCurrent', 'semanticStorageCurrent', 'semanticEVSECurrent')


def matches(page, handler, config, binder, runtime):
    required = ('| `/graphql/m2m/v1` | Implemented, default off |',
                '| `m2mCurrentSnapshot` | Unimplemented target |',
                '| Partial gateway settings | Rejected |')
    disabled = re.search(r'func \(config M2MGraphQLConfig\) Disabled\(\) bool \{(.*?)\n}', config, re.S)
    validate = re.search(r'func \(config M2MGraphQLConfig\) Validate\(\) error \{(.*?)\n}', config, re.S)
    return (all(row in page for row in required)
            and all(q in page and q in handler for q in QUERIES)
            and 'route                     = "/graphql/m2m/v1"' in handler
            and '"/graphql/m2m/v1"' in runtime
            and all('m2m-graphql-' + flag in page and '"m2m-graphql-' + flag + '"' in binder for flag in FLAGS)
            and 'm2m-graphql-enabled' not in page and '"m2m-graphql-enabled"' not in binder
            and disabled is not None and all(x in disabled.group(1) for x in ('ListenAddr == ""', 'ServerName == ""', 'ServerCertFile == ""', 'ServerKeyFile == ""', 'len(config.AllowedAssets) == 0'))
            and validate is not None and all(x in validate.group(1) for x in ('configuration is incomplete', 'empty allowed asset', 'duplicate allowed asset')))


# Self-contained excerpts of the gateway facts the pages must match, so the
# test does not depend on any provisioned external checkout.
HANDLER = '''route                     = "/graphql/m2m/v1"
case "SemanticPVCurrent": root = "semantic_pv_current"
case "SemanticStorageCurrent": root = "semantic_storage_current"
case "SemanticEVSECurrent": root = "semantic_evse_current"
"SemanticResources": {root: "semantic_resources"}
"SemanticTraversal": {root: "semantic_traversal"}
"SemanticLens": {root: "semantic_lens"}
"SemanticElementCatalog": {root: "semantic_element_catalog"}'''
CONFIG = '''func (config M2MGraphQLConfig) Disabled() bool {
	return config.ListenAddr == "" && config.ServerName == "" && config.ServerCertFile == "" &&
		config.ServerKeyFile == "" && len(config.AllowedAssets) == 0
}

func (config M2MGraphQLConfig) Validate() error {
	// configuration is incomplete / empty allowed asset / duplicate allowed asset
	return errors.New("configuration is incomplete: empty allowed asset or duplicate allowed asset")
}
'''
BINDER = '\n'.join('"m2m-graphql-' + flag + '"' for flag in FLAGS)
RUNTIME = '"/graphql/m2m/v1"'


def test_status_against_gateway_facts():
    handler, config, binder, runtime = HANDLER, CONFIG, BINDER, RUNTIME
    for path in PAGES:
        page = (ROOT / path).read_text()
        assert matches(page, handler, config, binder, runtime)
        for bad in (page.replace('| `/graphql/m2m/v1` | Implemented, default off |', '| `/wrong` | Implemented, default off |'),
                    page + '\nm2m-graphql-enabled',
                    page.replace('| Partial gateway settings | Rejected |', '| Partial gateway settings | Accepted |'),
                    page.replace('| `m2mCurrentSnapshot` | Unimplemented target |', '| `m2mCurrentSnapshot` | Implemented |')):
            assert not matches(bad, handler, config, binder, runtime)
        # Each query name catches a page or a listener that drops that one name.
        for name in QUERIES:
            assert not matches(page.replace(name, 'removed_query'), handler, config, binder, runtime)
            assert not matches(page, handler.replace(name, 'removed_query'), config, binder, runtime)


def test_pages_name_only_served_root_fields():
    for path in PAGES:
        page = (ROOT / path).read_text()
        assert not any(name in page for name in RETIRED_QUERIES)


# The fixed documents of the listener (the *FixedQuery constants of the handler).
WALK = ('$entry: semantic_graph_entry_input!, $direction: String!, $depth: Int!, '
        '$cut_id: String, $page_size: Int!, $page_token: String')
WALK_ARGUMENTS = ('entry: $entry, direction: $direction, depth: $depth, cut_id: $cut_id, '
                  'page_size: $page_size, page_token: $page_token')
CURRENT = ('query %s($request: m2m_current_snapshot_request!) '
           '{ %s(request: $request) { snapshot evaluation selections projection } }')
FIXED = {
    'SemanticResources': (
        'query SemanticResources($cut_id: String, $page_size: Int!, $page_token: String, $kind: String, $plane: String) '
        '{ semantic_resources(cut_id: $cut_id, page_size: $page_size, page_token: $page_token, kind: $kind, plane: $plane) }'),
    'SemanticTraversal': (
        f'query SemanticTraversal({WALK}, $lens: String, $planes: [String!], '
        '$definitions: [semantic_graph_element_ref_input!]) '
        f'{{ semantic_traversal({WALK_ARGUMENTS}, lens: $lens, planes: $planes, definitions: $definitions) }}'),
    'SemanticLens': f'query SemanticLens({WALK}, $lens: String!) {{ semantic_lens({WALK_ARGUMENTS}, lens: $lens) }}',
    'SemanticElementCatalog': 'query SemanticElementCatalog { semantic_element_catalog }',
    'SemanticPVCurrent': CURRENT % ('SemanticPVCurrent', 'semantic_pv_current'),
    'SemanticStorageCurrent': CURRENT % ('SemanticStorageCurrent', 'semantic_storage_current'),
    'SemanticEVSECurrent': CURRENT % ('SemanticEVSECurrent', 'semantic_evse_current'),
}
CONTRACTS = {
    'SemanticPVCurrent': 'PUBLIC_GRAPHQL_SEMANTIC_PV_V1',
    'SemanticStorageCurrent': 'PUBLIC_GRAPHQL_SEMANTIC_STORAGE_V1',
    'SemanticEVSECurrent': 'PUBLIC_GRAPHQL_SEMANTIC_EVSE_V1',
}
CODES = ['REQUEST_INVALID', 'QUERY_REJECTED', 'REQUEST_LIMIT_EXCEEDED', 'CONTRACT_INCOMPATIBLE',
         'ASSET_FORBIDDEN', 'SOURCE_UNAVAILABLE']
M2M_PAGE = (ROOT / PAGES[1]).read_text()


def shape(query):
    return print_ast(parse(query))


def refusal(body):
    """The code with which the listener refuses a graph read, or None."""
    if set(body) != {'operationName', 'query', 'variables'}:
        return 'REQUEST_INVALID'
    name = body['operationName']
    if name not in FIXED or shape(body['query']) != shape(FIXED[name]):
        return 'QUERY_REJECTED'
    declared = {item.variable.name.value: print_ast(item.type)
                for item in parse(FIXED[name]).definitions[0].variable_definitions}
    given = {key for key, value in body['variables'].items() if value is not None}
    required = {key for key, kind in declared.items() if kind.endswith('!')}
    return None if required <= given and set(body['variables']) <= set(declared) else 'REQUEST_INVALID'


# The allow-list index of the listener reads the newest cut (gatewayGraphAssetIndex).
CUT_CLAUSES = (
    'The listener serves a listing, a traversal and a lens from the newest cut only.',
    'When that is not the cut of the answer, the read is refused with `revision_conflict`.',
    'A `cut_id` of an earlier cut is refused, with or without a `page_token`, also while the '
    'gateway still keeps that cut for the local endpoint and MCP.',
    'A read without `cut_id` is refused when a new cut appears while it runs.',
    'discard the pages that you have and start again with the first page, without `cut_id` and `page_token`.',
)


def requests_section(page):
    return page.split('## Requests Of The Listener\n', 1)[1].split('\n## Archived Target Contract\n', 1)[0]


def check_requests(page):
    section = requests_section(page)
    documents = re.findall(r'```graphql\n(.*?)\n```', section, re.S)
    assert [shape(text) for text in documents] == [shape(text) for text in FIXED.values()]
    body, = (json.loads(text) for text in re.findall(r'```json\n(.*?)\n```', section, re.S))
    assert refusal(body) is None
    assert dict(re.findall(r'^\| `(Semantic\w+)` \| `(PUBLIC_\w+)` \|$', section, re.M)) == CONTRACTS
    assert re.findall(r'^\| `([A-Z_]+)` \| ', section, re.M) == CODES
    prose = ' '.join(section.split())
    for clause in ('exactly the members `operationName`, `query` and `variables`.',
                   '`query` is the fixed document of the operation, as printed here.',
                   'are for the local `/graphql` endpoint, and the listener refuses them.',
                   '`variables` holds only variables that the document declares.',
                   '`request` holds exactly `contract_id` and `asset_ref`, both strings:'):
        assert clause in prose, clause


def test_page_gives_the_fixed_requests_of_the_listener():
    check_requests(M2M_PAGE)
    assert '](../docs/platform/public-graphql-m2m-v1.md#requests-of-the-listener)' in (ROOT / PAGES[0]).read_text()


@pytest.mark.parametrize('old,new', (
    ('$page_size: Int!, $page_token: String, $kind', '$page_size: Int, $page_token: String, $kind'),
    ('  semantic_element_catalog\n', '  catalog: semantic_element_catalog\n'),
    ('"operationName": "SemanticLens"', '"operationName": "SemanticTraversal"'),
    ('    "page_size": 100,\n', ''),
    ('    "depth": 2,\n', '    "depth": 2,\n    "asset_ref": "asset:a",\n'),
    ('  "operationName": "SemanticLens",\n', ''),
    ('`PUBLIC_GRAPHQL_SEMANTIC_PV_V1`', '`PUBLIC_GRAPHQL_M2M_V1`'),
    ('| `QUERY_REJECTED` |', '| `QUERY_REFUSED` |'),
))
def test_request_drift_is_rejected(old, new):
    assert requests_section(M2M_PAGE).count(old) == 1
    with pytest.raises(AssertionError):
        check_requests(M2M_PAGE.replace(old, new))


def check_newest_cut(page):
    reads = requests_section(page).split('### Graph Reads\n', 1)[1].split('\n### ', 1)[0]
    prose = ' '.join(reads.split())
    for clause in CUT_CLAUSES:
        assert clause in prose, clause


def test_listener_promises_only_the_newest_cut():
    check_newest_cut(M2M_PAGE)
    graph_page = (ROOT / 'api/semantic-graph-read.md').read_text()
    assert '](../docs/platform/public-graphql-m2m-v1.md#graph-reads)' in graph_page


@pytest.mark.parametrize('clause', CUT_CLAUSES)
def test_missing_newest_cut_rule_is_rejected(clause):
    pattern = r'\s+'.join(re.escape(word) for word in clause.split())
    changed, count = re.subn(pattern, '', M2M_PAGE)
    assert count == 1
    with pytest.raises(AssertionError):
        check_newest_cut(changed)


def test_local_graph_examples_are_refused_by_the_listener():
    page = (ROOT / 'api/semantic-graph-read.md').read_text()
    assert '](../docs/platform/public-graphql-m2m-v1.md#requests-of-the-listener)' in page
    examples = re.findall(r'```graphql\n(.*?)\n```', page, re.S)
    assert len(examples) == 2
    for text, name in zip(examples, ('SemanticLens', 'SemanticTraversal')):
        for query in (text, text.replace('query {', f'query {name} {{', 1)):
            body = {'operationName': name, 'query': query, 'variables': {}}
            assert refusal(body) == 'QUERY_REJECTED'
