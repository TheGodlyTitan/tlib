# Phase 1 inventory · b63b8ec

**State for every manifest row is scanned, open for its listed owner.**
This is a triage record. No renames or final clean rulings were made.
Record subsequent dispositions against the exact paths. Phase 2 cross-checks
the nine public initializers and test_surface.py. Phase 9 owns every test
for the final test sweep, even where another phase edits it first. Phase 10
recounts both trees, compares lists and IDs and closes every open item.

Disk including ignored files except generated __pycache__ directories
matches the index. 231 SDK + 68 test Python files and 19 other files.
Six games, no added domains. See [scans](scans.md) and [baseline](baseline.md).

## Reading the manifest

List column gives literal length or missing followed by wildcard sources.
No dynamic lists, augmented exports, mangled declarations or classes nested
directly in classes found. 200 file/source wildcard pairs. Check imported
bindings before changing even a backend list. The module column selects
LU declarations, imported LU names, uppercase assignments and type statements.
See baseline supplement for Annotated and Callable aliases. Seven type
statements, no standalone LU type variables found. D in test_model_hierarchy
is local. Generic parameters remain scoped to their declarations.

Member counts are distinct spellings per file, including class assignments,
methods and direct self/cls writes. Plain includes fields and enum values.
The LU column includes protocol candidates like _missing_. Local LU covers
function-local declarations and assignments. Dunders and discard _ are
excluded from name candidates. Totals count def nodes including async,
conditional and type-checking branches separately from runtime exposure.
This is syntactic evidence, so inherited and generated contracts need the
runtime and caller checks below. A dash means no hit in that column.

## Decisions and dependencies

Each row applies to matching candidates in the manifest. Preserve existing
behavior until the owning phase verifies consumers and changes them together.

| Owner and rules | Candidates and consumers | Proposed ruling and risk |
|---|---|---|
| 2 → 3–8 · 1, 2, 7 | Every listed path, shared identity and incidental name in baseline. Root imports six stars. Query binds SearchQuery, events binds PAYLOAD_FREE_EVENTS, games bind extra Params. README and examples use utils, config, errors, lib and account. | Lock current lists independently. Keep unlisted bindings internal and retain working documented routes pending a compatibility decision. High risk of deleting historical paths or promoting transitive imports. Reconcile main deltas with release evidence before migration. |
| 2 → 5–8 · 1, 4 | Game CardParams refer to unlisted ExpansionParams. TYPE_CHECKING search overloads also name expansion/product dictionaries. EventCallback and EventDispatch describe callables. AccountNamespace is reached via account. | Review nested types by identity and whether users must name them. Preserve keyword dictionaries and operations. Avoid promising every intermediate constructor. High typing risk hidden by current BaseModel-only tests. |
| 3 · 2, 3, 6, 8 | __about__ has no list. Build and root consume __version__. lib aliases register validators, ScrydexEnum._missing_ uses _log_unknown, errors format via _clip. | Explicit backend version export, preserve metadata and Enum hook. Plain helper spellings outside public lists after tracing validator and cache references. Medium validation and error-text risk. |
| 3 · 4, 6 | SharedModel.__class_getitem__, _scoped, _type_name, __scope__, __reduce__ and _restore_scoped. test_surface and test_model_hierarchy inspect or round-trip them. | Retain old scrydex.models.shared._restore_scoped lookup for persisted pickle data. A new round trip alone misses old files. Preserve generated model names, identity, field aliases and validation hooks. High persistence risk. |
| 3 → 4 · 4, 8 | Config from_dict/from_json/generate_json, credentials, _fill_credentials, _secret_from_env, ENV_NAMES, SCHEMA_KEY, DEFAULT_DB_NAME. Client construction and test_local monkeypatch by string. | Keep plain public methods and generated inputs, LU validators owner-only. Preserve JSON, environment lookups, redaction and patch target. High configuration risk. |
| 4 · 3–5, 8 | Account plan tables, _resolve_level, API backoff and request_key, utils.setup_logging, AccountNamespace.get_usage and resolve_plan, _client._http. test_http patches sleep and test_response patches json.loads. | Plain internal tables and functions, retain retry constants and canonical keys. Coordinate host access with 6. Resolve documented usage() discrepancy before changing methods. High billing/cache risk. |
| 4 · 2–6, 8 | StorageManager helpers _route, _table, _windows and table constants, repositories' _split, _inline, _COLUMNS and delete limit. Public stats, coverage, prune, reindex, clear, vacuum. | Keep management operations and storage report fields. Plain standalone helpers outside facade, LU backing state. Review Repository methods as backend except listed types. Preserve SQLite names, includes and payload formats. High data risk. |
| 4 · 2, 6 | migrations/steps/__init__.py missing list. registry.py imports v001–v007 by module, consumes MIGRATION in order. test_migrations checks coverage. | Explicitly account for imported step modules, preserve historical step names, metadata, version and SQL resources. High upgrade risk. |
| 5 · 1–4, 6, 8 | query/query, lucene, sql each use _clause. Renderers recurse via _render. terms uses _MODE_STABLE. SearchResults.__aiter__ uses async _nothing. | Give local helpers plain distinct names where needed. Keep SearchQuery internal, SearchTerm builders, result properties and iterator contract intact. High escaping, binding and routing risk. |
| 5 → 6 · 3–6, 8 | _WireData and _WirePayload feed parse_event, _API_EVENTS maps wire names. _Handler.match, _check_arity and _unknown_name feed dispatch. receiver uses async _read_headers, _lookup, _respond and limits. | Plain module names without widening exports. Check schema titles, id/name/data/expansion_ids and event strings. Preserve add/collect/event/dispatch, verify/parse/serve and dir/getattr on_* discovery. High callback and wire risk. |
| 6 → 7–8 · 4–6, 8 | LocalScrydex overrides _default_config, _open_session and _open_storage. TCGClient uses _namespace_base on all six clients. NamespaceHost describes require, _read_plan and state. Namespace and account read host internals. | Document SDK hooks with signatures and lifecycle, retain public require, context and run operations. Review shared state with 4 before extracting. High inheritance and startup risk. |
| 6 → 7–8 · 4, 5, 8 | BaseResource get/fetch/search/sync and path/entity/nested/include/column flags serve resources. Cards, expansions and products override _write, _stored_all and _stored_matches. Resources and Pokémon listings call Namespace._url and _request. | Preserve backend operations without leaking fetch onto clients. Document SDK-only override points. Review shared request logic together. Keep plain public tcg, languages, api_version and model attributes used by tests and subclasses. High routing risk. |
| 6 · 1, 3, 6 | ImageClient calls _write_atomic and schedules _prune_folder. VisionSupertype references four games. test_images patches os.replace. | Plain helpers internal, preserve cache files and lazy vision boundary. Medium import and filesystem risk. |
| 7 · 3, 4, 8 | ListingSort reads _ORDER_BY. PokemonRepository.get_snapshot and stale_snapshots call _snapshot. Listings and tests depend on sort, page and snapshot keys. | Plain helpers outside enum, preserve listed repository and listing methods, query strings and stored rows. High cache risk. |
| 8 · 1, 4, 6, 8 | Five games use shared repositories, game model classes, _namespace_base and inherited operations. Gundam Color._missing_, Riftbound Domain, One Piece product params and Lorcana legality share consumers with 3/6/7. | Keep protocol hooks and enum values. Check language identities and game-specific distinctions against baseline. Do not recreate obsolete repositories without a compatibility decision. High type risk. |
| 9 · 2–8 | Support _as_ttl and _ROW_PRICE, test helpers such as _walk, _facade, _snapshot_key, integration _write. Fixture names, pytest_* hooks, credits, REFRESH, patch strings, CASES and collection IDs are consumers. | Update the _REFUSED import in test_lucene with phase 5 and review the _price alias of EVENT_PRICE in test_dispatch in phase 9. Plain ordinary helpers after collision checks. Keep local closures scoped and white-box access internal. Preserve pytest discovery and fixture injection. Six test files have lists, 62 missing lists need no blanket change. High collection and spend risk. |
| 10 · 1–8 | All rows plus references below. | Reconcile changes and new paths against frozen evidence. Explain every removal, skip and exception before closure. |

Phase 4 owns SQL resources, phase 9 owns tests/README and all eleven JSON
payloads, phase 10 checks py.typed packaging. Preserve fixture IDs and
wire keys. The README describes the One Piece product as synthetic.
Never refresh during this offline sweep.

## Python manifest

Tracked 318 untracked [] disk only [] missing []

| Path | Phase | Lists / stars | Module declarations | Member candidates | Local LU |
|---|---|---|---|---|---|
| `src/scrydex/__about__.py` | 3 | missing - | - | 0 plain, 0 LU | - |
| `src/scrydex/__init__.py` | 6 | 89 .clients .config .errors .lib .models .storage | - | 0 plain, 0 LU | - |
| `src/scrydex/account/__init__.py` | 4 | 4 .namespace .plan .usage | - | 0 plain, 0 LU | - |
| `src/scrydex/account/namespace.py` | 4 | 1 - | - | 2 plain, 1 LU _client | - |
| `src/scrydex/account/plan.py` | 4 | 2 - | _CREDITS _EVERY _FEATURES | 15 plain, 0 LU | - |
| `src/scrydex/account/usage.py` | 4 | 2 - | - | 10 plain, 0 LU | - |
| `src/scrydex/api/__init__.py` | 4 | 7 .http .response .utils | - | 0 plain, 0 LU | - |
| `src/scrydex/api/http.py` | 4 | 1 - | LOG | 2 plain, 4 LU _capped _client _config _raise_for_status | - |
| `src/scrydex/api/response.py` | 4 | 2 - | - | 14 plain, 1 LU _envelope | - |
| `src/scrydex/api/utils.py` | 4 | 4 - | BACKOFF_BASE BACKOFF_CEILING RETRY_STATUSES USAGE_PATH | 0 plain, 0 LU | - |
| `src/scrydex/clients/__init__.py` | 6 | 2 .local .unified | - | 0 plain, 0 LU | - |
| `src/scrydex/clients/local.py` | 6 | 1 - | - | 7 plain, 3 LU _default_config _open_session _open_storage | - |
| `src/scrydex/clients/unified.py` | 6 | 1 - | - | 6 plain, 0 LU | - |
| `src/scrydex/config/__init__.py` | 3 | 13 .http .images .model .scrydex .storage .types .utils .webhook | - | 0 plain, 0 LU | - |
| `src/scrydex/config/http.py` | 3 | 1 - | BASE_API_URL | 3 plain, 0 LU | - |
| `src/scrydex/config/images.py` | 3 | 1 - | - | 6 plain, 1 LU _folder_needs_a_cache | - |
| `src/scrydex/config/model.py` | 3 | 1 - | - | 1 plain, 1 LU _zero_ttl_is_forever | - |
| `src/scrydex/config/scrydex.py` | 3 | 1 - | ENV_NAMES SCHEMA_KEY SCHEMA_SUFFIX | 12 plain, 1 LU _fill_credentials | - |
| `src/scrydex/config/storage.py` | 3 | 1 - | - | 6 plain, 2 LU _path_needs_storage _validate_db_path | - |
| `src/scrydex/config/types.py` | 3 | 4 - | type Port type Seconds type TTL type URLPath | 0 plain, 0 LU | - |
| `src/scrydex/config/utils.py` | 3 | 8 - | APP_NAME DEFAULT_DB_NAME DEFAULT_IMAGE_DIR LOG | 0 plain, 0 LU | - |
| `src/scrydex/config/webhook.py` | 3 | 1 - | DEFAULT_PORT LOOPBACK_ADDRESS WEBHOOK_SECRET_ENV | 4 plain, 1 LU _secret_from_env | - |
| `src/scrydex/core/__init__.py` | 6 | 12 .cards .client .expansions .namespace .products .resource | - | 0 plain, 0 LU | - |
| `src/scrydex/core/cards.py` | 6 | 1 - | INCLUDE LOG | 10 plain, 9 LU _prefer_local _repository _served _stored _stored_all _stored_is_fresh _stored_matches _wanted _write | - |
| `src/scrydex/core/client.py` | 6 | 3 - | LOG _STALE_INCLUDES _is_a_namespace_host | 12 plain, 14 LU _closed _default_config _events _http _mark_stale _namespace_base _namespace_map _open_session _open_storage _read_plan _receiver _require_events _storage _webhooks | - |
| `src/scrydex/core/expansions.py` | 6 | 1 - | AUTO_MAX_AGE | 3 plain, 7 LU _prefer_local _repository _stored _stored_all _stored_is_fresh _stored_matches _write | - |
| `src/scrydex/core/namespace.py` | 6 | 1 - | LOG | 21 plain, 8 LU _cards _client _expansions _language_path _products _request _require _url | - |
| `src/scrydex/core/products.py` | 6 | 1 - | LOG | 5 plain, 6 LU _repository _stored _stored_all _stored_is_fresh _stored_matches _write | - |
| `src/scrydex/core/resource.py` | 6 | 5 - | LOG PAGE_SIZE | 16 plain, 23 LU _api_search _client _collection_url _namespace _only_local _params _prefer_local _prefix _repository _require_storage _routed _search_stored _served _storage _stored _stored_all _stored_is_fresh _stored_matches _sweep _ttl _url _wanted _write | - |
| `src/scrydex/errors.py` | 3 | 24 - | _clip | 25 plain, 0 LU | - |
| `src/scrydex/events/__init__.py` | 5 | 10 .dispatch .models .receiver | - | 0 plain, 0 LU | - |
| `src/scrydex/events/dispatch.py` | 5 | 1 - | LOG _check_arity _unknown_name class _Handler | 8 plain, 2 LU _handlers _tcg | - |
| `src/scrydex/events/models.py` | 5 | 8 - | EVENT_NAMES LOG PAYLOAD_FREE_EVENTS _API_EVENTS class _WireData class _WirePayload | 10 plain, 0 LU | - |
| `src/scrydex/events/receiver.py` | 5 | 2 - | LOG SIGNATURE_HEADER TOLERANCE_SECONDS _MAX_BODY_BYTES _MAX_CONNECTIONS _MAX_HEADER_BYTES _MAX_HEADER_LINES _READ_TIMEOUT _REASONS _SEEN_LIMIT _lookup _respond async _read_headers | 3 plain, 10 LU _dispatch _handle _is_duplicate _live _order _path _read_request _secret _seen _tasks | - |
| `src/scrydex/gundam/__init__.py` | 8 | 20 .client .enums .models .namespace .params | - | 0 plain, 0 LU | - |
| `src/scrydex/gundam/client.py` | 8 | 1 - | - | 0 plain, 1 LU _namespace_base | - |
| `src/scrydex/gundam/enums/__init__.py` | 8 | 12 .card_type .color .effect_keyword .effect_timing .expansion_type .rarity .trait .variant .zone | - | 0 plain, 0 LU | - |
| `src/scrydex/gundam/enums/card_type.py` | 8 | 1 - | - | 8 plain, 0 LU | - |
| `src/scrydex/gundam/enums/color.py` | 8 | 1 - | - | 5 plain, 1 LU _missing_ | - |
| `src/scrydex/gundam/enums/effect_keyword.py` | 8 | 1 - | - | 19 plain, 0 LU | - |
| `src/scrydex/gundam/enums/effect_timing.py` | 8 | 1 - | - | 41 plain, 0 LU | - |
| `src/scrydex/gundam/enums/expansion_type.py` | 8 | 1 - | - | 6 plain, 0 LU | - |
| `src/scrydex/gundam/enums/rarity.py` | 8 | 2 - | - | 9 plain, 0 LU | - |
| `src/scrydex/gundam/enums/trait.py` | 8 | 1 - | - | 62 plain, 0 LU | - |
| `src/scrydex/gundam/enums/variant.py` | 8 | 1 - | - | 5 plain, 0 LU | - |
| `src/scrydex/gundam/enums/zone.py` | 8 | 1 - | - | 2 plain, 0 LU | - |
| `src/scrydex/gundam/models/__init__.py` | 8 | 5 .base .card .card_effect .card_variant .expansion | - | 0 plain, 0 LU | - |
| `src/scrydex/gundam/models/base.py` | 8 | 1 - | - | 0 plain, 0 LU | - |
| `src/scrydex/gundam/models/card.py` | 8 | 1 - | - | 30 plain, 0 LU | - |
| `src/scrydex/gundam/models/card_effect.py` | 8 | 1 - | - | 3 plain, 0 LU | - |
| `src/scrydex/gundam/models/card_variant.py` | 8 | 1 - | - | 1 plain, 0 LU | - |
| `src/scrydex/gundam/models/expansion.py` | 8 | 1 - | - | 11 plain, 0 LU | - |
| `src/scrydex/gundam/namespace.py` | 8 | 1 - | - | 5 plain, 0 LU | - |
| `src/scrydex/gundam/params.py` | 8 | 2 - | - | 34 plain, 0 LU | - |
| `src/scrydex/images.py` | 6 | 1 - | IMAGE_HOST IMAGE_SCHEME PART_MAX_AGE PART_SUFFIX URL_SEGMENTS _prune_folder _write_atomic | 4 plain, 9 LU _cache_path _check_url _config _directory _fetch _pruned _read_cache _session _write_cache | - |
| `src/scrydex/lib/__init__.py` | 3 | 17 .aliases .card_condition .currency_code .enums .grade_value .grading_company .image_size .image_type .language .legality_status .marketplace .price_type .product_condition .sync .tcgs .trend_period | - | 0 plain, 0 LU | - |
| `src/scrydex/lib/aliases.py` | 3 | 3 - | _none_to_empty _slashes_to_dashes _str_to_list type ListOrEmpty | 0 plain, 0 LU | - |
| `src/scrydex/lib/card_condition.py` | 3 | 1 - | - | 5 plain, 0 LU | - |
| `src/scrydex/lib/currency_code.py` | 3 | 1 - | - | 2 plain, 0 LU | - |
| `src/scrydex/lib/enums.py` | 3 | 1 - | LOG PSEUDO_LIMIT _log_unknown | 1 plain, 1 LU _missing_ | - |
| `src/scrydex/lib/grade_value.py` | 3 | 1 - | - | 31 plain, 1 LU _missing_ | - |
| `src/scrydex/lib/grading_company.py` | 3 | 1 - | - | 12 plain, 0 LU | - |
| `src/scrydex/lib/image_size.py` | 3 | 1 - | - | 3 plain, 0 LU | - |
| `src/scrydex/lib/image_type.py` | 3 | 1 - | - | 2 plain, 0 LU | - |
| `src/scrydex/lib/language.py` | 3 | 2 - | - | 19 plain, 0 LU | - |
| `src/scrydex/lib/legality_status.py` | 3 | 1 - | - | 2 plain, 0 LU | - |
| `src/scrydex/lib/marketplace.py` | 3 | 1 - | - | 1 plain, 0 LU | - |
| `src/scrydex/lib/price_type.py` | 3 | 1 - | - | 2 plain, 0 LU | - |
| `src/scrydex/lib/product_condition.py` | 3 | 1 - | - | 1 plain, 0 LU | - |
| `src/scrydex/lib/sync.py` | 3 | 1 - | - | 3 plain, 0 LU | - |
| `src/scrydex/lib/tcgs.py` | 3 | 1 - | class TCG | 7 plain, 0 LU | - |
| `src/scrydex/lib/trend_period.py` | 3 | 1 - | - | 6 plain, 0 LU | - |
| `src/scrydex/lorcana/__init__.py` | 8 | 20 .client .enums .models .namespace .params | - | 0 plain, 0 LU | - |
| `src/scrydex/lorcana/client.py` | 8 | 1 - | - | 0 plain, 1 LU _namespace_base | - |
| `src/scrydex/lorcana/enums/__init__.py` | 8 | 10 .expansion_type .ink_type .language .legalities .rarity .subtype .supertype .variant | - | 0 plain, 0 LU | - |
| `src/scrydex/lorcana/enums/expansion_type.py` | 8 | 1 - | - | 3 plain, 0 LU | - |
| `src/scrydex/lorcana/enums/ink_type.py` | 8 | 1 - | - | 6 plain, 0 LU | - |
| `src/scrydex/lorcana/enums/language.py` | 8 | 2 - | - | 1 plain, 0 LU | - |
| `src/scrydex/lorcana/enums/legalities.py` | 8 | 1 - | - | 3 plain, 0 LU | - |
| `src/scrydex/lorcana/enums/rarity.py` | 8 | 1 - | - | 10 plain, 0 LU | - |
| `src/scrydex/lorcana/enums/subtype.py` | 8 | 1 - | - | 47 plain, 0 LU | - |
| `src/scrydex/lorcana/enums/supertype.py` | 8 | 1 - | - | 4 plain, 0 LU | - |
| `src/scrydex/lorcana/enums/variant.py` | 8 | 1 - | - | 3 plain, 0 LU | - |
| `src/scrydex/lorcana/models/__init__.py` | 8 | 7 .base .card .card_ability .card_keyword .card_legality .card_variant .expansion | - | 0 plain, 0 LU | - |
| `src/scrydex/lorcana/models/base.py` | 8 | 1 - | - | 0 plain, 0 LU | - |
| `src/scrydex/lorcana/models/card.py` | 8 | 1 - | - | 28 plain, 0 LU | - |
| `src/scrydex/lorcana/models/card_ability.py` | 8 | 1 - | - | 2 plain, 0 LU | - |
| `src/scrydex/lorcana/models/card_keyword.py` | 8 | 1 - | - | 2 plain, 0 LU | - |
| `src/scrydex/lorcana/models/card_legality.py` | 8 | 1 - | - | 3 plain, 0 LU | - |
| `src/scrydex/lorcana/models/card_variant.py` | 8 | 1 - | - | 0 plain, 0 LU | - |
| `src/scrydex/lorcana/models/expansion.py` | 8 | 1 - | - | 11 plain, 0 LU | - |
| `src/scrydex/lorcana/namespace.py` | 8 | 1 - | - | 5 plain, 0 LU | - |
| `src/scrydex/lorcana/params.py` | 8 | 2 - | - | 33 plain, 0 LU | - |
| `src/scrydex/models/__init__.py` | 3 | 16 .base .card_image .card_marketplace .card_price .card_variant .entity .pop_report .price_trend .shared .tcg | - | 0 plain, 0 LU | - |
| `src/scrydex/models/base.py` | 3 | 1 - | - | 0 plain, 0 LU | - |
| `src/scrydex/models/card_image.py` | 3 | 1 - | - | 5 plain, 0 LU | - |
| `src/scrydex/models/card_marketplace.py` | 3 | 1 - | - | 3 plain, 0 LU | - |
| `src/scrydex/models/card_price.py` | 3 | 1 - | - | 14 plain, 0 LU | - |
| `src/scrydex/models/card_variant.py` | 3 | 1 - | - | 5 plain, 0 LU | - |
| `src/scrydex/models/entity.py` | 3 | 5 - | - | 0 plain, 0 LU | - |
| `src/scrydex/models/pop_report.py` | 3 | 2 - | - | 9 plain, 0 LU | - |
| `src/scrydex/models/price_trend.py` | 3 | 1 - | - | 2 plain, 0 LU | - |
| `src/scrydex/models/shared.py` | 3 | 1 - | _restore_scoped _type_name | 0 plain, 1 LU _scoped | - |
| `src/scrydex/models/tcg.py` | 3 | 2 - | - | 0 plain, 0 LU | - |
| `src/scrydex/mtg/__init__.py` | 8 | 18 .client .enums .models .namespace .params | - | 0 plain, 0 LU | - |
| `src/scrydex/mtg/client.py` | 8 | 1 - | - | 0 plain, 1 LU _namespace_base | - |
| `src/scrydex/mtg/enums/__init__.py` | 8 | 10 .card_type .color .expansion_type .keyword .layout .rarity .supertype .variant | - | 0 plain, 0 LU | - |
| `src/scrydex/mtg/enums/card_type.py` | 8 | 1 - | - | 45 plain, 0 LU | - |
| `src/scrydex/mtg/enums/color.py` | 8 | 1 - | - | 5 plain, 0 LU | - |
| `src/scrydex/mtg/enums/expansion_type.py` | 8 | 1 - | - | 24 plain, 0 LU | - |
| `src/scrydex/mtg/enums/keyword.py` | 8 | 1 - | - | 779 plain, 0 LU | - |
| `src/scrydex/mtg/enums/layout.py` | 8 | 1 - | - | 25 plain, 0 LU | - |
| `src/scrydex/mtg/enums/rarity.py` | 8 | 1 - | - | 6 plain, 0 LU | - |
| `src/scrydex/mtg/enums/supertype.py` | 8 | 1 - | - | 6 plain, 0 LU | - |
| `src/scrydex/mtg/enums/variant.py` | 8 | 1 - | - | 7 plain, 0 LU | - |
| `src/scrydex/mtg/models/__init__.py` | 8 | 5 .base .card .card_ruling .card_variant .expansion | - | 0 plain, 0 LU | - |
| `src/scrydex/mtg/models/base.py` | 8 | 1 - | - | 0 plain, 0 LU | - |
| `src/scrydex/mtg/models/card.py` | 8 | 1 - | - | 27 plain, 0 LU | - |
| `src/scrydex/mtg/models/card_ruling.py` | 8 | 1 - | - | 2 plain, 0 LU | - |
| `src/scrydex/mtg/models/card_variant.py` | 8 | 1 - | - | 3 plain, 0 LU | - |
| `src/scrydex/mtg/models/expansion.py` | 8 | 1 - | - | 12 plain, 0 LU | - |
| `src/scrydex/mtg/namespace.py` | 8 | 1 - | - | 5 plain, 0 LU | - |
| `src/scrydex/mtg/params.py` | 8 | 2 - | - | 35 plain, 0 LU | - |
| `src/scrydex/one_piece/__init__.py` | 8 | 24 .client .enums .models .namespace .params | - | 0 plain, 0 LU | - |
| `src/scrydex/one_piece/client.py` | 8 | 1 - | - | 0 plain, 1 LU _namespace_base | - |
| `src/scrydex/one_piece/enums/__init__.py` | 8 | 14 .attribute .card_type .color .expansion_type .product_type .product_variant .rarity .subtype .tag .variant | - | 0 plain, 0 LU | - |
| `src/scrydex/one_piece/enums/attribute.py` | 8 | 1 - | - | 17 plain, 0 LU | - |
| `src/scrydex/one_piece/enums/card_type.py` | 8 | 1 - | - | 6 plain, 0 LU | - |
| `src/scrydex/one_piece/enums/color.py` | 8 | 1 - | - | 7 plain, 0 LU | - |
| `src/scrydex/one_piece/enums/expansion_type.py` | 8 | 1 - | - | 5 plain, 0 LU | - |
| `src/scrydex/one_piece/enums/product_type.py` | 8 | 1 - | - | 10 plain, 0 LU | - |
| `src/scrydex/one_piece/enums/product_variant.py` | 8 | 1 - | - | 1 plain, 0 LU | - |
| `src/scrydex/one_piece/enums/rarity.py` | 8 | 2 - | - | 10 plain, 0 LU | - |
| `src/scrydex/one_piece/enums/subtype.py` | 8 | 1 - | - | 167 plain, 0 LU | - |
| `src/scrydex/one_piece/enums/tag.py` | 8 | 1 - | - | 88 plain, 0 LU | - |
| `src/scrydex/one_piece/enums/variant.py` | 8 | 1 - | - | 184 plain, 0 LU | - |
| `src/scrydex/one_piece/models/__init__.py` | 8 | 7 .base .card .card_variant .expansion .product .product_price .product_variant | - | 0 plain, 0 LU | - |
| `src/scrydex/one_piece/models/base.py` | 8 | 1 - | - | 0 plain, 0 LU | - |
| `src/scrydex/one_piece/models/card.py` | 8 | 1 - | - | 24 plain, 0 LU | - |
| `src/scrydex/one_piece/models/card_variant.py` | 8 | 1 - | - | 1 plain, 0 LU | - |
| `src/scrydex/one_piece/models/expansion.py` | 8 | 1 - | - | 11 plain, 0 LU | - |
| `src/scrydex/one_piece/models/product.py` | 8 | 1 - | - | 8 plain, 0 LU | - |
| `src/scrydex/one_piece/models/product_price.py` | 8 | 1 - | - | 11 plain, 0 LU | - |
| `src/scrydex/one_piece/models/product_variant.py` | 8 | 1 - | - | 2 plain, 0 LU | - |
| `src/scrydex/one_piece/namespace.py` | 8 | 1 - | - | 7 plain, 0 LU | - |
| `src/scrydex/one_piece/params.py` | 8 | 3 - | - | 30 plain, 0 LU | - |
| `src/scrydex/pokemon/__init__.py` | 7 | 36 .client .enums .models .namespace .params .repository | - | 0 plain, 0 LU | - |
| `src/scrydex/pokemon/client.py` | 7 | 1 - | - | 0 plain, 1 LU _namespace_base | - |
| `src/scrydex/pokemon/enums/__init__.py` | 7 | 16 .energy .language .legalities .listing_sort .listing_source .product_type .product_variant .rarity .regulation_mark .subtype .supertype .variant | - | 0 plain, 0 LU | - |
| `src/scrydex/pokemon/enums/energy.py` | 7 | 1 - | - | 12 plain, 0 LU | - |
| `src/scrydex/pokemon/enums/language.py` | 7 | 2 - | - | 4 plain, 0 LU | - |
| `src/scrydex/pokemon/enums/legalities.py` | 7 | 1 - | - | 4 plain, 0 LU | - |
| `src/scrydex/pokemon/enums/listing_sort.py` | 7 | 1 - | _ORDER_BY | 5 plain, 0 LU | - |
| `src/scrydex/pokemon/enums/listing_source.py` | 7 | 1 - | - | 3 plain, 0 LU | - |
| `src/scrydex/pokemon/enums/product_type.py` | 7 | 1 - | - | 18 plain, 0 LU | - |
| `src/scrydex/pokemon/enums/product_variant.py` | 7 | 1 - | - | 6 plain, 0 LU | - |
| `src/scrydex/pokemon/enums/rarity.py` | 7 | 2 - | - | 76 plain, 0 LU | - |
| `src/scrydex/pokemon/enums/regulation_mark.py` | 7 | 1 - | - | 10 plain, 0 LU | - |
| `src/scrydex/pokemon/enums/subtype.py` | 7 | 1 - | - | 50 plain, 0 LU | - |
| `src/scrydex/pokemon/enums/supertype.py` | 7 | 1 - | - | 3 plain, 0 LU | - |
| `src/scrydex/pokemon/enums/variant.py` | 7 | 1 - | - | 411 plain, 0 LU | - |
| `src/scrydex/pokemon/listings.py` | 7 | 1 - | LOG | 4 plain, 4 LU _card_url _namespace _replace _repository | - |
| `src/scrydex/pokemon/models/__init__.py` | 7 | 16 .base .card .card_ability .card_additional_number .card_attack .card_legality .card_modifier .card_variant .expansion .listing .listing_snapshot .product .product_price .product_variant | - | 0 plain, 0 LU | - |
| `src/scrydex/pokemon/models/base.py` | 7 | 1 - | - | 0 plain, 0 LU | - |
| `src/scrydex/pokemon/models/card.py` | 7 | 2 - | - | 33 plain, 0 LU | - |
| `src/scrydex/pokemon/models/card_ability.py` | 7 | 1 - | - | 3 plain, 0 LU | - |
| `src/scrydex/pokemon/models/card_additional_number.py` | 7 | 1 - | - | 3 plain, 0 LU | - |
| `src/scrydex/pokemon/models/card_attack.py` | 7 | 1 - | - | 5 plain, 0 LU | - |
| `src/scrydex/pokemon/models/card_legality.py` | 7 | 1 - | - | 2 plain, 0 LU | - |
| `src/scrydex/pokemon/models/card_modifier.py` | 7 | 1 - | - | 2 plain, 0 LU | - |
| `src/scrydex/pokemon/models/card_variant.py` | 7 | 1 - | - | 0 plain, 0 LU | - |
| `src/scrydex/pokemon/models/expansion.py` | 7 | 2 - | - | 14 plain, 0 LU | - |
| `src/scrydex/pokemon/models/listing.py` | 7 | 1 - | - | 15 plain, 0 LU | - |
| `src/scrydex/pokemon/models/listing_snapshot.py` | 7 | 1 - | - | 5 plain, 0 LU | - |
| `src/scrydex/pokemon/models/product.py` | 7 | 1 - | - | 8 plain, 0 LU | - |
| `src/scrydex/pokemon/models/product_price.py` | 7 | 1 - | - | 11 plain, 0 LU | - |
| `src/scrydex/pokemon/models/product_variant.py` | 7 | 1 - | - | 2 plain, 0 LU | - |
| `src/scrydex/pokemon/namespace.py` | 7 | 1 - | - | 11 plain, 1 LU _listings | - |
| `src/scrydex/pokemon/params.py` | 7 | 3 - | - | 42 plain, 0 LU | - |
| `src/scrydex/pokemon/repository.py` | 7 | 1 - | _snapshot | 3 plain, 0 LU | - |
| `src/scrydex/query/__init__.py` | 5 | 19 .query .results .terms | - | 0 plain, 0 LU | - |
| `src/scrydex/query/lucene.py` | 5 | 1 - | _METACHARS _REFUSED _clause _quote _render _text | 0 plain, 0 LU | - |
| `src/scrydex/query/query.py` | 5 | 1 - | EXPANSION_ID LOG _bound _check_null _check_vocabulary _clause _clauses _is_list _local_only _resolve _stable _unwrap _warn_loose_expansion_id | 6 plain, 2 LU _model _tree | - |
| `src/scrydex/query/results.py` | 5 | 2 - | async _nothing | 8 plain, 4 LU _meta _read _source _walk | - |
| `src/scrydex/query/sql.py` | 5 | 1 - | _ESCAPES _bind _cast _clause _compare _equals _extract _like _presence _render _subject _text | 0 plain, 0 LU | - |
| `src/scrydex/query/terms.py` | 5 | 17 - | BOOLEAN LOCAL_ONLY _MODE_STABLE type Node | 25 plain, 0 LU | - |
| `src/scrydex/riftbound/__init__.py` | 8 | 16 .client .enums .models .namespace .params | - | 0 plain, 0 LU | - |
| `src/scrydex/riftbound/client.py` | 8 | 1 - | - | 0 plain, 1 LU _namespace_base | - |
| `src/scrydex/riftbound/enums/__init__.py` | 8 | 9 .card_type .domain .expansion_type .rarity .subtype .supertype .variant | - | 0 plain, 0 LU | - |
| `src/scrydex/riftbound/enums/card_type.py` | 8 | 1 - | - | 7 plain, 0 LU | - |
| `src/scrydex/riftbound/enums/domain.py` | 8 | 1 - | - | 7 plain, 0 LU | - |
| `src/scrydex/riftbound/enums/expansion_type.py` | 8 | 1 - | - | 2 plain, 0 LU | - |
| `src/scrydex/riftbound/enums/rarity.py` | 8 | 1 - | - | 5 plain, 0 LU | - |
| `src/scrydex/riftbound/enums/subtype.py` | 8 | 1 - | - | 137 plain, 0 LU | - |
| `src/scrydex/riftbound/enums/supertype.py` | 8 | 1 - | - | 4 plain, 0 LU | - |
| `src/scrydex/riftbound/enums/variant.py` | 8 | 1 - | - | 2 plain, 0 LU | - |
| `src/scrydex/riftbound/models/__init__.py` | 8 | 4 .base .card .card_variant .expansion | - | 0 plain, 0 LU | - |
| `src/scrydex/riftbound/models/base.py` | 8 | 1 - | - | 0 plain, 0 LU | - |
| `src/scrydex/riftbound/models/card.py` | 8 | 1 - | - | 28 plain, 0 LU | - |
| `src/scrydex/riftbound/models/card_variant.py` | 8 | 1 - | - | 0 plain, 0 LU | - |
| `src/scrydex/riftbound/models/expansion.py` | 8 | 1 - | - | 11 plain, 0 LU | - |
| `src/scrydex/riftbound/namespace.py` | 8 | 1 - | - | 5 plain, 0 LU | - |
| `src/scrydex/riftbound/params.py` | 8 | 2 - | - | 32 plain, 0 LU | - |
| `src/scrydex/storage/__init__.py` | 4 | 12 .manager .migrations .repositories .storage | - | 0 plain, 0 LU | - |
| `src/scrydex/storage/manager.py` | 4 | 4 - | LOG _ENTITIES _PRODUCTS _PRUNE_WINDOW _RECORDS_HELD _RECORD_HELD _REINDEX_BATCH _route _table async _windows | 19 plain, 7 LU _entities _entity_tables _held _held_keys _products _rebuild _storage | - |
| `src/scrydex/storage/migrations/__init__.py` | 4 | 7 - | - | 0 plain, 0 LU | - |
| `src/scrydex/storage/migrations/migration.py` | 4 | 2 - | - | 3 plain, 0 LU | - |
| `src/scrydex/storage/migrations/registry.py` | 4 | 2 - | MIGRATIONS SCHEMA_VERSION | 0 plain, 0 LU | - |
| `src/scrydex/storage/migrations/runner.py` | 4 | 3 - | LOG | 0 plain, 0 LU | - |
| `src/scrydex/storage/migrations/steps/__init__.py` | 4 | missing - | - | 0 plain, 0 LU | - |
| `src/scrydex/storage/migrations/steps/v001_reject_pre_json_entities.py` | 4 | 1 - | MIGRATION | 0 plain, 0 LU | - |
| `src/scrydex/storage/migrations/steps/v002_drop_pre_expansion_coverage.py` | 4 | 1 - | LOG MIGRATION | 0 plain, 0 LU | - |
| `src/scrydex/storage/migrations/steps/v003_drop_pre_snapshot_listings.py` | 4 | 1 - | LOG MIGRATION | 0 plain, 0 LU | - |
| `src/scrydex/storage/migrations/steps/v004_add_cards_includes_columns.py` | 4 | 1 - | INCLUDES_COLUMNS LOG MIGRATION | 0 plain, 0 LU | - |
| `src/scrydex/storage/migrations/steps/v005_drop_misspelled_response_indexes.py` | 4 | 1 - | MIGRATION MISSPELLED_INDEXES | 0 plain, 0 LU | - |
| `src/scrydex/storage/migrations/steps/v006_add_metadata_schema_version.py` | 4 | 1 - | LOG MIGRATION | 0 plain, 0 LU | - |
| `src/scrydex/storage/migrations/steps/v007_rename_coverage_domain_to_tcg.py` | 4 | 1 - | LOG MIGRATION | 0 plain, 0 LU | - |
| `src/scrydex/storage/repositories/__init__.py` | 4 | 7 .base .cards .coverage .expansions .products .responses | - | 0 plain, 0 LU | - |
| `src/scrydex/storage/repositories/base.py` | 4 | 2 - | - | 5 plain, 2 LU _connection _ttl | - |
| `src/scrydex/storage/repositories/cards.py` | 4 | 1 - | _DYNAMIC _inline _split | 13 plain, 2 LU _dynamic _upsert_dynamic | - |
| `src/scrydex/storage/repositories/coverage.py` | 4 | 2 - | COVERAGE_FLAGS | 4 plain, 1 LU _local | - |
| `src/scrydex/storage/repositories/expansions.py` | 4 | 1 - | - | 7 plain, 0 LU | - |
| `src/scrydex/storage/repositories/includes.py` | 4 | 2 - | _COLUMNS | 4 plain, 0 LU | - |
| `src/scrydex/storage/repositories/products.py` | 4 | 1 - | - | 10 plain, 0 LU | - |
| `src/scrydex/storage/repositories/responses.py` | 4 | 1 - | _KEYS_PER_DELETE | 7 plain, 0 LU | - |
| `src/scrydex/storage/storage.py` | 4 | 1 - | API_VERSION LOG _ENTITY_SCHEMA _PREFIX _SHARED_SCHEMA | 6 plain, 9 LU _conn _db_path _discard_responses _init_metadata _init_schema _load_schema _max_response_bytes _opening _writing | - |
| `src/scrydex/utils/__init__.py` | 4 | 3 .datetime .logging .validation | - | 0 plain, 0 LU | - |
| `src/scrydex/utils/datetime.py` | 4 | 1 - | - | 0 plain, 0 LU | - |
| `src/scrydex/utils/logging.py` | 4 | 1 - | _resolve_level | 3 plain, 0 LU | - |
| `src/scrydex/utils/validation.py` | 4 | 1 - | - | 0 plain, 0 LU | - |
| `src/scrydex/vision.py` | 6 | 8 - | type VisionSupertype | 19 plain, 0 LU | - |
| `tests/conftest.py` | 9 | missing - | CREDITS REFRESH | 0 plain, 0 LU | - |
| `tests/integration/conftest.py` | 9 | 3 - | CREDITS HERE REFRESH REFRESH_MODULE UNKNOWN_COST _LEDGER _PRICES | 7 plain, 1 LU _opened | - |
| `tests/integration/test_pokemon.py` | 9 | missing - | CARD_ID | 0 plain, 0 LU | - |
| `tests/integration/test_refresh.py` | 9 | missing - | CARDS EXPANSIONS GRADED_CARD_ID LISTINGS SEALED TABLE _write | 0 plain, 0 LU | - |
| `tests/integration/test_usage.py` | 9 | missing - | - | 0 plain, 0 LU | - |
| `tests/support/cases.py` | 9 | 8 - | CASES PAGE_SIZE RECORDS USAGE | 27 plain, 0 LU | - |
| `tests/support/fakes.py` | 9 | 3 - | _as_ttl | 8 plain, 1 LU _body | - |
| `tests/support/payloads.py` | 9 | 3 - | FETCHED_AT PAYLOADS | 0 plain, 0 LU | - |
| `tests/support/prices.py` | 9 | 6 - | EVENT_PRICE POP_REPORT ROW_GRADED_PRICE ROW_RAW_PRICE WALK_GRADED_PRICE WALK_RAW_PRICE _ROW_PRICE | 0 plain, 0 LU | - |
| `tests/unit/account/test_namespace.py` | 9 | missing - | - | 0 plain, 0 LU | - |
| `tests/unit/account/test_plans.py` | 9 | missing - | POKEMON async _walk | 0 plain, 0 LU | - |
| `tests/unit/api/test_http.py` | 9 | missing - | CAPPED NOT_FOUND PATH SENTINEL | 3 plain, 0 LU | - |
| `tests/unit/api/test_response.py` | 9 | missing - | PAGE _response | 0 plain, 0 LU | - |
| `tests/unit/api/test_status_errors.py` | 9 | missing - | FORBIDDEN_PATH MISSING_PATH SERVER_PATH _http | 0 plain, 0 LU | - |
| `tests/unit/clients/test_local.py` | 9 | missing - | CARD EXPANSION_ID | 0 plain, 0 LU | - |
| `tests/unit/clients/test_unified.py` | 9 | missing - | MTG_CARD NAMESPACES POKEMON_CARD STANDALONE | 0 plain, 0 LU | - |
| `tests/unit/config/test_config.py` | 9 | missing - | _config | 0 plain, 0 LU | - |
| `tests/unit/config/test_generate_json.py` | 9 | missing - | SECRETS | 0 plain, 0 LU | - |
| `tests/unit/conftest.py` | 9 | 1 - | - | 0 plain, 0 LU | - |
| `tests/unit/core/test_cards.py` | 9 | missing - | CARD_MODELS _ids _over | 0 plain, 0 LU | - |
| `tests/unit/core/test_client.py` | 9 | missing - | CARD_PATH async _enter | 0 plain, 0 LU | - |
| `tests/unit/core/test_collection.py` | 9 | missing - | _ids _over async _walk | 0 plain, 0 LU | - |
| `tests/unit/core/test_coverage_scopes.py` | 9 | missing - | CARD_SCOPES EXPANSION_ID PRODUCT_SCOPES _resource | 0 plain, 0 LU | - |
| `tests/unit/core/test_expansions.py` | 9 | missing - | _ids _over async _walk | 0 plain, 0 LU | - |
| `tests/unit/core/test_mtg_expansion_streaming.py` | 9 | missing - | ALL_EXPANSIONS_PATH EXPANSION EXPANSIONS IDS async _walk | 0 plain, 0 LU | - |
| `tests/unit/core/test_mtg_streaming.py` | 9 | missing - | ALL_CARDS_PATH CARD CARDS IDS async _walk | 0 plain, 0 LU | - |
| `tests/unit/core/test_tcg_clients.py` | 9 | missing - | CASES | 0 plain, 0 LU | - |
| `tests/unit/events/test_dispatch.py` | 9 | missing - | CARD EXPANSION_ID GRADED_PRICES POP_REPORTS RAW_PRICES import _price | 4 plain, 0 LU | - |
| `tests/unit/events/test_models.py` | 9 | missing - | GRADED_PRICES POP_REPORTS RAW_PRICES | 0 plain, 0 LU | - |
| `tests/unit/events/test_receiver.py` | 9 | missing - | GRADED_PRICES PATH POP_REPORTS RAW_PRICES SECRET | 2 plain, 0 LU | - |
| `tests/unit/lib/test_aliases.py` | 9 | missing - | RELEASE SUBTYPES | 0 plain, 0 LU | - |
| `tests/unit/lib/test_enums.py` | 9 | missing - | CARD | 1 plain, 0 LU | - |
| `tests/unit/lib/test_shared_enums.py` | 9 | missing - | CASES CATALOGUED IDS TOLERANT TOLERANT_IDS TOLERANT_MEMBERS | 0 plain, 0 LU | - |
| `tests/unit/lib/test_sync.py` | 9 | missing - | DAY NOTHING _ids _over async _walk | 0 plain, 0 LU | - |
| `tests/unit/models/test_card_image.py` | 9 | missing - | IMAGE | 0 plain, 0 LU | - |
| `tests/unit/models/test_model_hierarchy.py` | 9 | missing - | BY_NAME CASES FACADES IMAGE KIND_BASES MARKETPLACE SCOPED_MODELS SHARED_MODELS TCG_BASES URL _card _graded_card _others _priced_card | 9 plain, 0 LU | - |
| `tests/unit/models/test_null_lists.py` | 9 | missing - | CASES _card | 0 plain, 0 LU | - |
| `tests/unit/models/test_tcg_models.py` | 9 | missing - | CASES | 6 plain, 0 LU | - |
| `tests/unit/one_piece/test_products.py` | 9 | missing - | ALL_PRODUCTS ALL_PRODUCTS_PATH EXPANSION_ID EXPANSION_PRODUCTS EXPANSION_PRODUCTS_PATH PRODUCT PRODUCT_PATH async _walk | 0 plain, 0 LU | - |
| `tests/unit/pokemon/test_enums.py` | 9 | missing - | CARD ENUMS | 0 plain, 0 LU | - |
| `tests/unit/pokemon/test_languages.py` | 9 | missing - | ALL_CARDS_PATH ALL_EXPANSIONS_PATH ALL_PRODUCTS ALL_PRODUCTS_PATH BODIES CARD CARD_B_ID CARD_B_LISTINGS CARD_B_LISTINGS_PATH CARD_LISTINGS CARD_LISTINGS_PATH COLLECTIONS EXPANSION EXPANSIONS EXPANSION_CARDS EXPANSION_CARDS_PATH EXPANSION_ID EXPANSION_IDS EXPANSION_PRODUCTS EXPANSION_PRODUCTS_PATH LISTING PRODUCT PRODUCT_EXPANSION_ID _http | 0 plain, 0 LU | - |
| `tests/unit/pokemon/test_listings.py` | 9 | missing - | ALL_CARDS_PATH ALL_EXPANSIONS_PATH ALL_PRODUCTS ALL_PRODUCTS_PATH BODIES CARD CARD_B_ID CARD_B_LISTINGS CARD_B_LISTINGS_PATH CARD_LISTINGS CARD_LISTINGS_PATH COLLECTIONS EXPANSION EXPANSIONS EXPANSION_CARDS EXPANSION_CARDS_PATH EXPANSION_ID EXPANSION_IDS EXPANSION_PRODUCTS EXPANSION_PRODUCTS_PATH LISTING PRODUCT PRODUCT_EXPANSION_ID _http _snapshot_key async _age_snapshot | 0 plain, 0 LU | - |
| `tests/unit/pokemon/test_models.py` | 9 | missing - | CARD NUMBERS | 0 plain, 0 LU | - |
| `tests/unit/pokemon/test_products.py` | 9 | missing - | ALL_CARDS_PATH ALL_EXPANSIONS_PATH ALL_PRODUCTS ALL_PRODUCTS_PATH BODIES CARD CARD_B_ID CARD_B_LISTINGS CARD_B_LISTINGS_PATH CARD_LISTINGS CARD_LISTINGS_PATH COLLECTIONS EXPANSION EXPANSIONS EXPANSION_CARDS EXPANSION_CARDS_PATH EXPANSION_ID EXPANSION_IDS EXPANSION_PRODUCTS EXPANSION_PRODUCTS_PATH LISTING PRODUCT PRODUCT_EXPANSION_ID _http async _walk | 0 plain, 0 LU | - |
| `tests/unit/pokemon/test_repository.py` | 9 | missing - | CARD_ID PARAMS UPDATED_AT _listing async _write | 0 plain, 0 LU | - |
| `tests/unit/pokemon/test_resources.py` | 9 | missing - | ALL_CARDS_PATH ALL_EXPANSIONS_PATH ALL_PRODUCTS ALL_PRODUCTS_PATH BAD_CARD BODIES CARD CARD_B_ID CARD_B_LISTINGS CARD_B_LISTINGS_PATH CARD_KEY CARD_LISTINGS CARD_LISTINGS_PATH CARD_PATH COLLECTIONS EXPANSION EXPANSIONS EXPANSION_CARDS EXPANSION_CARDS_PATH EXPANSION_ID EXPANSION_IDS EXPANSION_PRODUCTS EXPANSION_PRODUCTS_PATH LISTING PRODUCT PRODUCT_EXPANSION_ID _http async _age_card async _store_aged_body async _walk | 0 plain, 0 LU | - |
| `tests/unit/query/test_card_search.py` | 9 | missing - | CARD CARDS CARDS_PATH FILTER IDS | 0 plain, 0 LU | - |
| `tests/unit/query/test_local.py` | 9 | missing - | ANCIENT CARD DECEMBER JANUARY JANUARY_2 SEEDED _card async _ids | 0 plain, 0 LU | - |
| `tests/unit/query/test_lucene.py` | 9 | missing - | import _REFUSED | 0 plain, 0 LU | - |
| `tests/unit/query/test_params.py` | 9 | missing - | CARDS CARD_IDS IDS OTHERS PAIRS | 0 plain, 0 LU | - |
| `tests/unit/query/test_resource_search.py` | 9 | missing - | CARD EXPANSION EXPANSIONS EXPANSIONS_PATH PRODUCT PRODUCTS PRODUCTS_PATH | 0 plain, 0 LU | - |
| `tests/unit/query/test_results.py` | 9 | missing - | async _counting | 0 plain, 0 LU | - |
| `tests/unit/query/test_routing.py` | 9 | missing - | BASE1_PATH CARD CARDS_PATH HELD RARITY _stable_query | 0 plain, 0 LU | - |
| `tests/unit/query/test_terms.py` | 9 | missing - | DOTTED NESTED | 0 plain, 0 LU | - |
| `tests/unit/storage/test_coverage.py` | 9 | missing - | CARD CARDS CARDS_PATH CATALOGUE_PATH COLLECTIONS EXPANSION_ID PRODUCT PRODUCTS PRODUCTS_PATH | 0 plain, 0 LU | - |
| `tests/unit/storage/test_entities.py` | 9 | missing - | BOTH CARD EXPANSION EXPANSION_ID PREFIX PRODUCT VARIANT _card _dynamic _variants async _includes async _rows async _upsert | 0 plain, 0 LU | - |
| `tests/unit/storage/test_fresh_filter.py` | 9 | missing - | HOUR | 0 plain, 0 LU | - |
| `tests/unit/storage/test_includes.py` | 9 | missing - | BITS IDS | 0 plain, 0 LU | - |
| `tests/unit/storage/test_manager.py` | 9 | missing - | CARD CARDS_PATH MINIMAL PARAMS PRODUCT PRODUCTS_PATH | 0 plain, 0 LU | - |
| `tests/unit/storage/test_migrations.py` | 9 | missing - | STEP_MODULE async _tables | 0 plain, 0 LU | - |
| `tests/unit/storage/test_repositories.py` | 9 | missing - | CASES EARLIER _at async _upsert | 0 plain, 0 LU | - |
| `tests/unit/storage/test_schema.py` | 9 | missing - | CARDS_INDEX CARDS_TABLE EXPANSIONS_TABLE OWN_TABLES POP_REPORTS_TABLE PREFIXES PRICES_TABLE SHARED_TABLES async _columns async _drop_the_version_column async _forget_the_metadata_row async _misspelled_indexes async _old_coverage_table async _response_indexes async _sdk_versions async _stamp async _version | 0 plain, 0 LU | - |
| `tests/unit/test_examples.py` | 9 | missing - | EXAMPLES _scrydex_imports | 0 plain, 0 LU | - |
| `tests/unit/test_images.py` | 9 | missing - | CACHE_PATHS PNG URL | 0 plain, 0 LU | - |
| `tests/unit/test_ledger.py` | 9 | missing - | INI LIVE_CONFTEST NEEDS_CREDENTIALS OVERSPEND PRICES ROOT_CONFTEST TESTS UNDERSPEND UNIT _refresh_module _tree | 0 plain, 0 LU | - |
| `tests/unit/test_offline.py` | 9 | missing - | _config | 0 plain, 0 LU | - |
| `tests/unit/test_surface.py` | 9 | missing - | PACKAGES ROOT TCGS _facade _owned _runtime_dependencies | 0 plain, 0 LU | - |
| `tests/unit/utils/test_logging.py` | 9 | missing - | - | 0 plain, 0 LU | - |

Totals {'class async': 139, 'class def': 200, 'local async': 57, 'local def': 9, 'missing src': 2, 'missing tests': 62, 'module async': 450, 'module def': 593, 'phase 3': 39, 'phase 4': 35, 'phase 5': 10, 'phase 6': 13, 'phase 7': 34, 'phase 8': 100, 'phase 9': 68, 'stars': 200, 'type aliases': 7}

## Non-Python references

- src/scrydex/py.typed
- src/scrydex/storage/schema/coverage.sql
- src/scrydex/storage/schema/entities.sql
- src/scrydex/storage/schema/metadata.sql
- src/scrydex/storage/schema/one_piece.sql
- src/scrydex/storage/schema/pokemon.sql
- src/scrydex/storage/schema/responses.sql
- tests/README.md
- tests/support/payloads/card.json
- tests/support/payloads/expansion.json
- tests/support/payloads/gundam/card.json
- tests/support/payloads/listing.json
- tests/support/payloads/lorcana/card.json
- tests/support/payloads/mtg/card.json
- tests/support/payloads/one_piece/card.json
- tests/support/payloads/one_piece/product.json
- tests/support/payloads/product.json
- tests/support/payloads/riftbound/card.json
- tests/support/payloads/usage.json
