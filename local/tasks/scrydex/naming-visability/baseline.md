# Original naming and visibility baseline · 2026-12-16

Freeze this record. Append subsequent results to [progress](progress.md).
Checkout `code-placement` at `b63b8ecbb3b9c2a9190c1b17cbd64573710ba33e`.
Only .gitignore modified and .local/branches/code-placement/progress.md
deleted, both unstaged. Python 3.14.3 imported src/scrydex/__init__.py
from the workspace. [Recipes](scans.md) and [commands](progress.md#offline-reproduction)
reproduce the scans. Keep the original [unit IDs](unit.txt) and
[integration IDs](integration.txt) for phase 9.

## Offline results

58 surface passed. 2,012 unit collected, 2,010 passed and two skipped at
tests/unit/core/test_tcg_clients.py:290 because Pokémon and One Piece serve
sealed products. Three integration cases collected only. No live execution
or refresh. All four playground checks passed. Both scoped diff checks clean.
Sandbox run separately produced 1,022 passes and 990 errors. The first
fixture failed creating pytest-of-albie (WinError 5). The identical suite
with temporary directory access passed with the two skips above.
No outstanding unit failures.

## Compatibility evidence

No local tags or dist artifact. Local main and origin/main at 5d0bc5a
carry a v0.11 commit message but declare 1.0.0, as do HEAD and the
unversioned build tree (build/lib still lists BaseDomain). No evidence
identifies that build as a published distribution. Use main as a historical
proxy and db30089 (domain-namespace) as the immediate pre-placement
comparison. Deltas below compare literal initializer lists against current
runtime names. They cannot establish historical object identities or the
last published wheel. No registry requests were made.

All nine lists match db30089. Relative to main, root Domain and DomainModel,
six game *Domain classes and five game repositories disappeared. Review
migration policy before restoring aliases or declaring removals safe.
Riftbound's own Domain remains listed. The old and current root spellings
must not be conflated with that enum. See the [inventory](inventory.md)
for owners. Tests should freeze current names while these decisions remain open.

## Reading the snapshot

Each namespace below passed its own new interpreter probe for a bound
parent path, unique names, exact wildcard imports, identity, and absence
of eager vision loading. Incidental bindings are observed in the parent
process and may depend on import order. Identity groups use object identity,
including the four shared Language and LanguageCode bindings. Pokémon
and Lorcana Rarity and LegalityFormat differ. Shared LegalityStatus and
ProductCondition match their lib originals. All 24 errors match errors.py.
Root __version__ is identical to __about__.__version__ and outside __all__.

The keyword index groups identical keyword sets by first encountered
object path, including inherited SDK methods and inspectable constructors.
It omits self, cls, positional-only and variadic positional parameters,
enum constructors and operations without keywords. A signature alone
does not promise construction. The supplement records static TypedDict
keys behind **params, including nested expansion and product types that
are unlisted. Preserve accepted spellings while reviewing type reachability.

## Documentation and operations

- README lines 17–89 and 280–283 use root Scrydex, ScrydexConfig and
  LocalScrydex plus pokemon.PokemonClient, PokemonCard and Rarity.
  Async context entry returns the client. Both routes await get_card and
  yield a PokemonCard with readable fields. Keep config overrides including
  http.timeout and storage.db_path.
- Lines 100–225 cover expansion and product retrieval, async iteration,
  sync_cards(card_id= or expansion_id=), sync_expansions, sync_catalog,
  sync_products, pokemon.Language, Supertype and ListingSort, query.exact
  and startswith, search_cards(name=), discovery, snapshot reads and refresh.
  SearchResults supports async iteration, awaited first (possibly None)
  and to_list, plus source, as_of, complete and total_count properties.
- Lines 259–267 use storage.stats, coverage, prune(dry_run=), reindex,
  clear(tcg=) and vacuum. Line 292 and docs/clients.md:161 call usage(),
  absent on Scrydex. The actual async path is client.account.get_usage()
  returning AccountUsage (tests/integration/test_usage.py:29). Resolve in
  phases 4/6. README:354 teaches scrydex.utils.setup_logging despite the
  supported root setup_logging. docs/errors.md and examples also use
  unlisted prefixes. docs/models.md:296 names absent pokemon.CardSupertype
  where the facade lists Supertype. Preserve working bindings pending review.
- Example 14 and events/dispatch.py support async on_* methods and decorator
  registration. on_ready takes no event, other handlers receive an event.
  Keep parse and dispatch usable independently. The literal hook names,
  callback filters and example import paths follow below.

## Exact exports

### scrydex (89)

`APIError AccountUsage ApiDate AuthenticationError AuthorizationError CardCondition CardEntity CardImage CardMarketplace CardPrice CardVariant ConfigError Coverage CoverageRepository CreditCapError CurrencyCode DailyUsage EntityModel ExpansionEntity Feature GradeCount GradeValue GradingCompany GundamClient HTTPConfig ImageClient ImageError ImageSize ImageType ImagesConfig LibraryError ListingEntity LocalOnlyError LocalScrydex LorcanaClient MTGClient Marketplace ModelError ModelValidationError NotFoundError OnePieceClient Plan PlanAccessError PokemonClient PopulationReport PriceTrend PriceType ProductEntity PruneReport QueryError RateLimitError ResponseRepository RiftboundClient Scrydex ScrydexConfig ScrydexEnum ScrydexException ScrydexModel ScrydexStorage ServerError SharedModel StorageConfig StorageError StorageManager StorageMigrationError StorageRequiredError StorageStats StrList SyncResult TCG TCGModel TrendPeriod UnknownPlanError UnsupportedLanguageError UnsupportedResourceError WebhookConfig WebhookError WebhookSignatureError default_cache_dir events get_env_fallback gundam lorcana mtg one_piece pokemon query riftbound setup_logging`

Incidental plain bindings: CardRepository ConfigModel ExpansionRepository LegalityStatus ListOrEmpty Migration Port ProductCondition ProductRepository Repository Seconds TTL URLPath account api clients config core default_cache_db errors images is_tcg_base lib models storage utils

From 5d0bc5a removed `Domain DomainModel`, added `TCG TCGModel UnsupportedResourceError`.

From db30089 removed `-`, added `-`.

### scrydex.events (10)

`EVENT_NAMES Event EventDispatcher PopulationUpdate PriceUpdate ReadyEvent SIGNATURE_HEADER UnknownEvent WebhookReceiver parse_event`

Incidental plain bindings: PAYLOAD_FREE_EVENTS dispatch models receiver

From 5d0bc5a removed `-`, added `-`.

From db30089 removed `-`, added `-`.

### scrydex.gundam (20)

`CardType Color EffectKeyword EffectTiming ExpansionType GundamCard GundamCardEffect GundamCardParams GundamCardVariant GundamClient GundamExpansion GundamModel GundamNamespace Language LanguageCode Rarity RarityCode Trait Variant Zone`

Incidental plain bindings: GundamExpansionParams client enums models namespace params

From 5d0bc5a removed `GundamDomain GundamRepository`, added `GundamNamespace`.

From db30089 removed `-`, added `-`.

### scrydex.lorcana (20)

`ExpansionType InkType Language LanguageCode LegalityFormat LegalityStatus LorcanaCard LorcanaCardAbility LorcanaCardKeyword LorcanaCardLegality LorcanaCardParams LorcanaCardVariant LorcanaClient LorcanaExpansion LorcanaModel LorcanaNamespace Rarity Subtype Supertype Variant`

Incidental plain bindings: LorcanaExpansionParams client enums models namespace params

From 5d0bc5a removed `LorcanaDomain LorcanaRepository`, added `LorcanaNamespace`.

From db30089 removed `-`, added `-`.

### scrydex.mtg (18)

`CardType Color ExpansionType Keyword Language LanguageCode Layout MTGCard MTGCardParams MTGCardRuling MTGCardVariant MTGClient MTGExpansion MTGModel MTGNamespace Rarity Supertype Variant`

Incidental plain bindings: MTGExpansionParams client enums models namespace params

From 5d0bc5a removed `MTGDomain MTGRepository`, added `MTGNamespace`.

From db30089 removed `-`, added `-`.

### scrydex.one_piece (24)

`Attribute CardType Color ExpansionType Language LanguageCode OnePieceCard OnePieceCardParams OnePieceCardVariant OnePieceClient OnePieceExpansion OnePieceModel OnePieceNamespace OnePieceProduct OnePieceProductPrice OnePieceProductVariant ProductCondition ProductType ProductVariant Rarity RarityCode Subtype Tag Variant`

Incidental plain bindings: OnePieceExpansionParams OnePieceProductParams client enums models namespace params

From 5d0bc5a removed `OnePieceDomain OnePieceRepository`, added `OnePieceNamespace`.

From db30089 removed `-`, added `-`.

### scrydex.pokemon (36)

`EnergyType Language LanguageCode LegalityFormat LegalityStatus ListingSnapshot ListingSort ListingSource PokemonCard PokemonCardAbility PokemonCardAdditionalNumber PokemonCardAttack PokemonCardLegality PokemonCardModifier PokemonCardParams PokemonCardTranslation PokemonCardVariant PokemonClient PokemonExpansion PokemonExpansionTranslation PokemonListing PokemonModel PokemonNamespace PokemonProduct PokemonProductPrice PokemonProductVariant PokemonRepository ProductCondition ProductType ProductVariant Rarity RarityCode RegulationMark Subtype Supertype Variant`

Incidental plain bindings: PokemonExpansionParams PokemonProductParams client enums listings models namespace params repository

From 5d0bc5a removed `PokemonDomain`, added `PokemonNamespace`.

From db30089 removed `-`, added `-`.

### scrydex.query (19)

`SearchResults SearchTerm Source after any_of before between contains endswith exact exists gt gte has_all lt lte missing none_of startswith`

Incidental plain bindings: SearchQuery lucene query results sql terms

From 5d0bc5a removed `-`, added `-`.

From db30089 removed `-`, added `-`.

### scrydex.riftbound (16)

`CardType Domain ExpansionType Language LanguageCode Rarity RiftboundCard RiftboundCardParams RiftboundCardVariant RiftboundClient RiftboundExpansion RiftboundModel RiftboundNamespace Subtype Supertype Variant`

Incidental plain bindings: RiftboundExpansionParams client enums models namespace params

From 5d0bc5a removed `RiftboundDomain RiftboundRepository`, added `RiftboundNamespace`.

From db30089 removed `-`, added `-`.

## Equal by identity across paths

- scrydex.GundamClient = scrydex.gundam.GundamClient
- scrydex.LorcanaClient = scrydex.lorcana.LorcanaClient
- scrydex.MTGClient = scrydex.mtg.MTGClient
- scrydex.OnePieceClient = scrydex.one_piece.OnePieceClient
- scrydex.PokemonClient = scrydex.pokemon.PokemonClient
- scrydex.RiftboundClient = scrydex.riftbound.RiftboundClient
- scrydex.gundam.Language = scrydex.mtg.Language = scrydex.one_piece.Language = scrydex.riftbound.Language
- scrydex.gundam.LanguageCode = scrydex.mtg.LanguageCode = scrydex.one_piece.LanguageCode = scrydex.riftbound.LanguageCode
- scrydex.lorcana.LegalityStatus = scrydex.pokemon.LegalityStatus
- scrydex.one_piece.ProductCondition = scrydex.pokemon.ProductCondition

## Public keyword index

~~~
scrydex.APIError  ->  message status_code
scrydex.AccountUsage  ->  total_credits_consumed overage_credits_consumed credits_remaining period_start period_end daily_usage
scrydex.AuthenticationError  ->  path message
scrydex.AuthorizationError, scrydex.CreditCapError  ->  path message code
scrydex.CardImage  ->  type small medium large
scrydex.CardImage.get_url  ->  size
scrydex.CardMarketplace  ->  name product_id purchase_url
scrydex.CardPrice  ->  condition grade company is_perfect is_signed is_error type low mid high market currency source_currency trends
scrydex.CardVariant, scrydex.lorcana.LorcanaCardVariant, scrydex.mtg.MTGCardVariant, scrydex.pokemon.PokemonCardVariant, scrydex.riftbound.RiftboundCardVariant  ->  name images marketplaces pop_reports prices
scrydex.Coverage  ->  tcg resource expansion_id record_count held synced_at features
scrydex.CoverageRepository  ->  connection local
scrydex.CoverageRepository.count, scrydex.CoverageRepository.execute, scrydex.CoverageRepository.fetchall, scrydex.CoverageRepository.fetchone, scrydex.CoverageRepository.stream, scrydex.ResponseRepository.count, scrydex.ResponseRepository.execute, scrydex.ResponseRepository.fetchall, scrydex.ResponseRepository.fetchone, scrydex.ResponseRepository.stream, scrydex.ScrydexStorage.count, scrydex.ScrydexStorage.execute, scrydex.ScrydexStorage.fetchall, scrydex.ScrydexStorage.fetchone, scrydex.ScrydexStorage.stream, scrydex.pokemon.PokemonRepository.count, scrydex.pokemon.PokemonRepository.execute, scrydex.pokemon.PokemonRepository.fetchall, scrydex.pokemon.PokemonRepository.fetchone, scrydex.pokemon.PokemonRepository.stream  ->  sql params
scrydex.CoverageRepository.is_complete  ->  scope held features
scrydex.CoverageRepository.is_fresh  ->  scope max_age
scrydex.CoverageRepository.mark_stale  ->  tcg expansion_ids features
scrydex.CoverageRepository.upsert  ->  scope record_count synced_at features
scrydex.DailyUsage  ->  date credits_consumed
scrydex.GradeCount  ->  grade count
scrydex.GundamClient, scrydex.LocalScrydex, scrydex.LorcanaClient, scrydex.MTGClient, scrydex.OnePieceClient, scrydex.PokemonClient, scrydex.RiftboundClient, scrydex.Scrydex  ->  config
scrydex.GundamClient.dispatch, scrydex.LocalScrydex.dispatch, scrydex.LorcanaClient.dispatch, scrydex.MTGClient.dispatch, scrydex.OnePieceClient.dispatch, scrydex.PokemonClient.dispatch, scrydex.RiftboundClient.dispatch, scrydex.Scrydex.dispatch, scrydex.events.EventDispatcher.dispatch  ->  event
scrydex.GundamClient.event, scrydex.LocalScrydex.event, scrydex.LorcanaClient.event, scrydex.MTGClient.event, scrydex.OnePieceClient.event, scrydex.PokemonClient.event, scrydex.RiftboundClient.event, scrydex.Scrydex.event, scrydex.events.EventDispatcher.event  ->  name tcg expansion_ids
scrydex.GundamClient.get_all_cards, scrydex.LorcanaClient.get_all_cards, scrydex.MTGClient.get_all_cards, scrydex.OnePieceClient.get_all_cards, scrydex.PokemonClient.get_all_cards, scrydex.RiftboundClient.get_all_cards, scrydex.gundam.GundamNamespace.get_all_cards, scrydex.lorcana.LorcanaNamespace.get_all_cards, scrydex.mtg.MTGNamespace.get_all_cards, scrydex.one_piece.OnePieceNamespace.get_all_cards, scrydex.pokemon.PokemonNamespace.get_all_cards, scrydex.riftbound.RiftboundNamespace.get_all_cards  ->  limit pop_reports raw_prices graded_prices
scrydex.GundamClient.get_card, scrydex.LorcanaClient.get_card, scrydex.MTGClient.get_card, scrydex.OnePieceClient.get_card, scrydex.PokemonClient.get_card, scrydex.RiftboundClient.get_card, scrydex.gundam.GundamNamespace.get_card, scrydex.lorcana.LorcanaNamespace.get_card, scrydex.mtg.MTGNamespace.get_card, scrydex.one_piece.OnePieceNamespace.get_card, scrydex.pokemon.PokemonNamespace.get_card, scrydex.riftbound.RiftboundNamespace.get_card  ->  card_id pop_reports raw_prices graded_prices
scrydex.GundamClient.get_expansion, scrydex.GundamClient.get_expansion_products, scrydex.LorcanaClient.get_expansion, scrydex.LorcanaClient.get_expansion_products, scrydex.MTGClient.get_expansion, scrydex.MTGClient.get_expansion_products, scrydex.OnePieceClient.get_expansion, scrydex.OnePieceClient.get_expansion_products, scrydex.PokemonClient.get_expansion, scrydex.PokemonClient.get_expansion_products, scrydex.RiftboundClient.get_expansion, scrydex.RiftboundClient.get_expansion_products, scrydex.gundam.GundamNamespace.get_expansion, scrydex.gundam.GundamNamespace.get_expansion_products, scrydex.lorcana.LorcanaNamespace.get_expansion, scrydex.lorcana.LorcanaNamespace.get_expansion_products, scrydex.mtg.MTGNamespace.get_expansion, scrydex.mtg.MTGNamespace.get_expansion_products, scrydex.one_piece.OnePieceNamespace.get_expansion, scrydex.one_piece.OnePieceNamespace.get_expansion_products, scrydex.pokemon.PokemonNamespace.get_expansion, scrydex.pokemon.PokemonNamespace.get_expansion_products, scrydex.riftbound.RiftboundNamespace.get_expansion, scrydex.riftbound.RiftboundNamespace.get_expansion_products  ->  expansion_id
scrydex.GundamClient.get_expansion_cards, scrydex.LorcanaClient.get_expansion_cards, scrydex.MTGClient.get_expansion_cards, scrydex.OnePieceClient.get_expansion_cards, scrydex.PokemonClient.get_expansion_cards, scrydex.RiftboundClient.get_expansion_cards, scrydex.gundam.GundamNamespace.get_expansion_cards, scrydex.lorcana.LorcanaNamespace.get_expansion_cards, scrydex.mtg.MTGNamespace.get_expansion_cards, scrydex.one_piece.OnePieceNamespace.get_expansion_cards, scrydex.pokemon.PokemonNamespace.get_expansion_cards, scrydex.riftbound.RiftboundNamespace.get_expansion_cards  ->  expansion_id limit pop_reports raw_prices graded_prices
scrydex.GundamClient.get_product, scrydex.LorcanaClient.get_product, scrydex.MTGClient.get_product, scrydex.OnePieceClient.get_product, scrydex.PokemonClient.get_product, scrydex.RiftboundClient.get_product, scrydex.gundam.GundamNamespace.get_product, scrydex.lorcana.LorcanaNamespace.get_product, scrydex.mtg.MTGNamespace.get_product, scrydex.one_piece.OnePieceNamespace.get_product, scrydex.pokemon.PokemonNamespace.get_product, scrydex.riftbound.RiftboundNamespace.get_product  ->  product_id
scrydex.GundamClient.parse, scrydex.LocalScrydex.parse, scrydex.LorcanaClient.parse, scrydex.MTGClient.parse, scrydex.OnePieceClient.parse, scrydex.PokemonClient.parse, scrydex.RiftboundClient.parse, scrydex.Scrydex.parse, scrydex.events.WebhookReceiver.parse, scrydex.events.WebhookReceiver.verify  ->  body headers
scrydex.GundamClient.run, scrydex.LocalScrydex.run, scrydex.LorcanaClient.run, scrydex.MTGClient.run, scrydex.OnePieceClient.run, scrydex.PokemonClient.run, scrydex.RiftboundClient.run, scrydex.Scrydex.run  ->  log_level log_handler root_logger
scrydex.GundamClient.search_cards, scrydex.GundamClient.search_expansions, scrydex.GundamClient.search_products, scrydex.LorcanaClient.search_cards, scrydex.LorcanaClient.search_expansions, scrydex.LorcanaClient.search_products, scrydex.MTGClient.search_cards, scrydex.MTGClient.search_expansions, scrydex.MTGClient.search_products, scrydex.OnePieceClient.search_cards, scrydex.OnePieceClient.search_expansions, scrydex.OnePieceClient.search_products, scrydex.PokemonClient.search_cards, scrydex.PokemonClient.search_expansions, scrydex.PokemonClient.search_products, scrydex.RiftboundClient.search_cards, scrydex.RiftboundClient.search_expansions, scrydex.RiftboundClient.search_products, scrydex.gundam.GundamNamespace.search_cards, scrydex.gundam.GundamNamespace.search_expansions, scrydex.gundam.GundamNamespace.search_products, scrydex.lorcana.LorcanaNamespace.search_cards, scrydex.lorcana.LorcanaNamespace.search_expansions, scrydex.lorcana.LorcanaNamespace.search_products, scrydex.mtg.MTGNamespace.search_cards, scrydex.mtg.MTGNamespace.search_expansions, scrydex.mtg.MTGNamespace.search_products, scrydex.one_piece.OnePieceNamespace.search_cards, scrydex.one_piece.OnePieceNamespace.search_expansions, scrydex.one_piece.OnePieceNamespace.search_products, scrydex.pokemon.PokemonNamespace.search_cards, scrydex.pokemon.PokemonNamespace.search_expansions, scrydex.pokemon.PokemonNamespace.search_products, scrydex.riftbound.RiftboundNamespace.search_cards, scrydex.riftbound.RiftboundNamespace.search_expansions, scrydex.riftbound.RiftboundNamespace.search_products  ->  local limit **params
scrydex.GundamClient.sync_cards, scrydex.LorcanaClient.sync_cards, scrydex.MTGClient.sync_cards, scrydex.OnePieceClient.sync_cards, scrydex.PokemonClient.sync_cards, scrydex.RiftboundClient.sync_cards, scrydex.gundam.GundamNamespace.sync_cards, scrydex.lorcana.LorcanaNamespace.sync_cards, scrydex.mtg.MTGNamespace.sync_cards, scrydex.one_piece.OnePieceNamespace.sync_cards, scrydex.pokemon.PokemonNamespace.sync_cards, scrydex.riftbound.RiftboundNamespace.sync_cards  ->  card_id expansion_id max_age language pop_reports raw_prices graded_prices
scrydex.GundamClient.sync_catalog, scrydex.GundamClient.sync_expansions, scrydex.LorcanaClient.sync_catalog, scrydex.LorcanaClient.sync_expansions, scrydex.MTGClient.sync_catalog, scrydex.MTGClient.sync_expansions, scrydex.OnePieceClient.sync_catalog, scrydex.OnePieceClient.sync_expansions, scrydex.PokemonClient.sync_catalog, scrydex.PokemonClient.sync_expansions, scrydex.RiftboundClient.sync_catalog, scrydex.RiftboundClient.sync_expansions, scrydex.gundam.GundamNamespace.sync_catalog, scrydex.gundam.GundamNamespace.sync_expansions, scrydex.lorcana.LorcanaNamespace.sync_catalog, scrydex.lorcana.LorcanaNamespace.sync_expansions, scrydex.mtg.MTGNamespace.sync_catalog, scrydex.mtg.MTGNamespace.sync_expansions, scrydex.one_piece.OnePieceNamespace.sync_catalog, scrydex.one_piece.OnePieceNamespace.sync_expansions, scrydex.pokemon.PokemonNamespace.sync_catalog, scrydex.pokemon.PokemonNamespace.sync_expansions, scrydex.riftbound.RiftboundNamespace.sync_catalog, scrydex.riftbound.RiftboundNamespace.sync_expansions  ->  expansion_id max_age language
scrydex.GundamClient.sync_products, scrydex.LorcanaClient.sync_products, scrydex.MTGClient.sync_products, scrydex.OnePieceClient.sync_products, scrydex.PokemonClient.sync_products, scrydex.RiftboundClient.sync_products, scrydex.gundam.GundamNamespace.sync_products, scrydex.lorcana.LorcanaNamespace.sync_products, scrydex.mtg.MTGNamespace.sync_products, scrydex.one_piece.OnePieceNamespace.sync_products, scrydex.pokemon.PokemonNamespace.sync_products, scrydex.riftbound.RiftboundNamespace.sync_products  ->  product_id expansion_id max_age
scrydex.HTTPConfig  ->  timeout max_retries base_url
scrydex.ImageClient  ->  config transport
scrydex.ImageClient.download  ->  url path
scrydex.ImageClient.get_bytes  ->  url
scrydex.ImageClient.prune  ->  max_bytes
scrydex.ImageError  ->  message url status_code
scrydex.ImagesConfig  ->  enabled directory ttl max_cache_bytes timeout
scrydex.LocalOnlyError, scrydex.StorageRequiredError  ->  asked
scrydex.ModelValidationError  ->  model raw_data validation_error
scrydex.NotFoundError  ->  tcg resource id
scrydex.PlanAccessError  ->  features plan
scrydex.PokemonClient.discover_listings, scrydex.pokemon.PokemonNamespace.discover_listings  ->  card_id sort n
scrydex.PokemonClient.get_listings, scrydex.pokemon.PokemonNamespace.get_listings, scrydex.pokemon.PokemonRepository.get_snapshot  ->  card_id sort
scrydex.PokemonClient.refresh_listings, scrydex.pokemon.PokemonNamespace.refresh_listings  ->  card_id max_age max_snapshots
scrydex.PopulationReport  ->  company total grade_total qualified_grade_total half_grade_total grades external_id
scrydex.PriceTrend  ->  price_change percent_change
scrydex.PruneReport  ->  rows bytes
scrydex.QueryError  ->  reason field value suggestions
scrydex.RateLimitError  ->  path message retry_after
scrydex.ResponseRepository, scrydex.pokemon.PokemonRepository  ->  connection ttl
scrydex.ResponseRepository.delete_keys  ->  keys
scrydex.ResponseRepository.delete_path  ->  path
scrydex.ResponseRepository.delete_tcg, scrydex.StorageManager.clear, scrydex.StorageManager.reindex, scrydex.events.EventDispatcher  ->  tcg
scrydex.ResponseRepository.get  ->  request_key
scrydex.ResponseRepository.stored  ->  tcg with_body
scrydex.ResponseRepository.upsert  ->  response
scrydex.ScrydexConfig  ->  api_key team_id plan http storage images webhook
scrydex.ScrydexConfig.from_dict  ->  config **overrides
scrydex.ScrydexConfig.from_json  ->  path **overrides
scrydex.ScrydexConfig.generate_json  ->  path overwrite schema
scrydex.ScrydexStorage  ->  db_path local max_response_bytes
scrydex.ServerError  ->  path status_code message
scrydex.StorageConfig  ->  enabled db_path endpoint_ttl entity_ttl max_response_bytes
scrydex.StorageManager  ->  storage
scrydex.StorageManager.prune  ->  responses max_bytes dry_run
scrydex.StorageMigrationError  ->  message at target step
scrydex.StorageStats  ->  path bytes responses entities
scrydex.SyncResult  ->  cards expansions products
scrydex.UnknownPlanError  ->  monthly_credits
scrydex.UnsupportedLanguageError  ->  tcg language supported
scrydex.UnsupportedResourceError  ->  tcg resource
scrydex.WebhookConfig  ->  secret host port path
scrydex.WebhookSignatureError  ->  reason
scrydex.default_cache_dir  ->  app
scrydex.get_env_fallback  ->  key filepath
scrydex.setup_logging  ->  level handler root_logger
scrydex.events.Event, scrydex.events.ReadyEvent  ->  id name tcg received_at
scrydex.events.EventDispatcher.add  ->  name callback tcg expansion_ids
scrydex.events.EventDispatcher.collect  ->  owner
scrydex.events.PopulationUpdate  ->  id name tcg received_at expansion_ids
scrydex.events.PriceUpdate  ->  id name tcg received_at type expansion_ids
scrydex.events.UnknownEvent  ->  id name tcg received_at data
scrydex.events.WebhookReceiver  ->  secret path dispatch
scrydex.events.WebhookReceiver.serve  ->  host port
scrydex.events.parse_event  ->  body
scrydex.gundam.GundamCard  ->  id name type number printed_number rarity_code rarity block level cost converted_cost colors effects rules zones traits link attack_points hit_points release_date source_title origin images expansion language language_code expansion_sort_order printings variants fetched_at
scrydex.gundam.GundamCardEffect  ->  keywords timings text
scrydex.gundam.GundamCardVariant, scrydex.one_piece.OnePieceCardVariant  ->  name images marketplaces pop_reports prices printings
scrydex.gundam.GundamExpansion  ->  id name code type total release_date logo symbol language language_code fetched_at
scrydex.gundam.GundamNamespace, scrydex.lorcana.LorcanaNamespace, scrydex.mtg.MTGNamespace, scrydex.one_piece.OnePieceNamespace, scrydex.pokemon.PokemonNamespace, scrydex.riftbound.RiftboundNamespace  ->  client
scrydex.lorcana.LorcanaCard  ->  id name version number printed_number ink_types supertype subtypes rarity cost strength willpower lore_value keywords abilities rules source flavor_text artists legalities release_date images expansion language language_code expansion_sort_order variants fetched_at
scrydex.lorcana.LorcanaCardAbility, scrydex.lorcana.LorcanaCardKeyword  ->  name text
scrydex.lorcana.LorcanaCardLegality  ->  format status legality
scrydex.lorcana.LorcanaExpansion  ->  id name type code total printed_total release_date language language_code logo fetched_at
scrydex.mtg.MTGCard  ->  id name supertypes subtypes types type number color_identity colors mana_cost mana_value power toughness rules rarity artist keywords layout faces images variants rulings expansion language language_code expansion_sort_order fetched_at
scrydex.mtg.MTGCardRuling  ->  date text
scrydex.mtg.MTGExpansion  ->  id name code type block total release_date is_foil_only is_online_only logo symbol fetched_at
scrydex.one_piece.OnePieceCard  ->  id name number printed_number cost power life counter attribute type colors subtypes printings tags rarity rarity_code rules images expansion language language_code expansion_sort_order variants fetched_at
scrydex.one_piece.OnePieceExpansion  ->  id name type total printed_total total_unique_variants release_date logo language language_code fetched_at
scrydex.one_piece.OnePieceProduct, scrydex.pokemon.PokemonProduct  ->  id name type description images expansion expansion_sort_order variants
scrydex.one_piece.OnePieceProductPrice, scrydex.pokemon.PokemonProductPrice  ->  condition is_perfect is_signed is_error type low mid high market currency trends
scrydex.one_piece.OnePieceProductVariant, scrydex.pokemon.PokemonProductVariant  ->  name prices
scrydex.pokemon.ListingSnapshot  ->  card_id sort params data updated_at
scrydex.pokemon.PokemonCard  ->  id name supertype subtypes types hp evolves_from abilities attacks weaknesses resistances retreat_cost converted_retreat_cost rules number printed_number additional_numbers rarity rarity_code artist national_pokedex_numbers regulation_mark legalities flavor_text images expansion language language_code expansion_sort_order translation variants fetched_at
scrydex.pokemon.PokemonCardAbility  ->  name text type
scrydex.pokemon.PokemonCardAdditionalNumber  ->  name number printed_number
scrydex.pokemon.PokemonCardAttack  ->  cost converted_energy_cost name text damage
scrydex.pokemon.PokemonCardLegality  ->  format status
scrydex.pokemon.PokemonCardModifier  ->  type value
scrydex.pokemon.PokemonCardTranslation  ->  name supertype subtypes types rules abilities attacks weaknesses resistances retreat_cost evolves_from flavor_text rarity expansion
scrydex.pokemon.PokemonExpansion  ->  id name series code total printed_total language language_code release_date is_online_only logo symbol translation fetched_at
scrydex.pokemon.PokemonExpansionTranslation  ->  name
scrydex.pokemon.PokemonListing  ->  id source card_id title variant company grade is_perfect is_error is_signed url price currency sold_at fetched_at
scrydex.pokemon.PokemonRepository.stale_snapshots  ->  card_id max_age limit
scrydex.pokemon.PokemonRepository.upsert_snapshot  ->  card_id sort params listings updated_at
scrydex.query.SearchResults  ->  walk source meta
scrydex.query.SearchTerm  ->  op values
scrydex.query.after, scrydex.query.before, scrydex.query.contains, scrydex.query.endswith, scrydex.query.exact, scrydex.query.gt, scrydex.query.gte, scrydex.query.lt, scrydex.query.lte, scrydex.query.startswith  ->  value
scrydex.query.between  ->  low high
scrydex.riftbound.RiftboundCard  ->  id name number printed_number energy might power might_bonus domain domains supertypes type subtypes artist rarity rules effect flavor_text release_date origin images expansion language language_name language_code expansion_sort_order variants fetched_at
scrydex.riftbound.RiftboundExpansion  ->  id name type code total printed_total release_date logo language language_code fetched_at
~~~

## Representative signatures

~~~
Scrydex (config: 'ScrydexConfig | None' = None) -> 'None'
Scrydex.run (self, *, log_level: 'int | str | None' = None, log_handler: 'logging.Handler | None' = None, root_logger: 'bool' = False) -> 'None'
Scrydex.event (self, name: 'str | EventCallback | None' = None, *, tcg: 'TCG | None' = None, expansion_ids: 'str | Iterable[str] | None' = None) -> 'EventCallback | Callable[[EventCallback], EventCallback]'
Scrydex.parse (self, body: 'bytes', headers: 'Mapping[str, str]') -> 'Event'
Scrydex.dispatch (self, event: 'Event') -> 'None'
LocalScrydex (config: 'ScrydexConfig | None' = None) -> 'None'
ScrydexConfig.from_json (path: 'str | Path', **overrides: 'Any') -> 'Self'
pokemon.PokemonClient (config: 'ScrydexConfig | None' = None) -> 'None'
pokemon.PokemonClient.get_card (self, card_id: 'str', *, pop_reports: 'bool' = False, raw_prices: 'bool' = False, graded_prices: 'bool' = False) -> 'CardT'
pokemon.PokemonNamespace.get_card (self, card_id: 'str', *, pop_reports: 'bool' = False, raw_prices: 'bool' = False, graded_prices: 'bool' = False) -> 'CardT'
pokemon.PokemonNamespace.search_cards (self, *, local: 'bool | None' = None, limit: 'int | None' = None, **params: 'Any') -> 'SearchResults[CardT]'
pokemon.PokemonNamespace.sync_catalog (self, *, expansion_id: 'str | None' = None, max_age: 'timedelta | None' = None, language: 'Language | LanguageCode | str | None' = None) -> 'SyncResult'
pokemon.PokemonNamespace.get_listings (self, card_id: 'str', sort: 'ListingSort' = <ListingSort.NEWEST: 'newest'>) -> 'ListingSnapshot | None'
query.SearchResults.__aiter__ (self) -> 'AsyncIterator[ModelT]'
query.SearchResults.first (self) -> 'ModelT | None'
query.SearchResults.to_list (self) -> 'list[ModelT]'
events.EventDispatcher.add (self, name: 'str', callback: 'EventCallback', *, tcg: 'TCG | None' = None, expansion_ids: 'str | Iterable[str] | None' = None) -> 'None'
StorageManager.clear (self, *, tcg: 'TCG | str | None' = None) -> 'int'
EVENT_NAMES ['on_event', 'on_graded_price_update', 'on_pop_report_update', 'on_price_update', 'on_raw_price_update', 'on_ready']
~~~

## Search parameter dictionaries and static aliases

~~~
src/scrydex/api/response.py Envelope count data page page_size total_count
src/scrydex/core/client.py EventCallback = Callable[..., Coroutine[Any, Any, None]]
src/scrydex/events/dispatch.py EventCallback = Callable[..., Coroutine[Any, Any, None]]
src/scrydex/events/receiver.py EventDispatch = Callable[[Event], Coroutine[Any, Any, None]]
src/scrydex/gundam/params.py GundamCardParams attack_points block colors converted_cost cost effects expansion expansion_sort_order fetched_at hit_points id images language language_code level link name number origin printed_number printings rarity rarity_code release_date rules source_title traits type variants zones
src/scrydex/gundam/params.py GundamExpansionParams code fetched_at id language language_code logo name release_date symbol total type
src/scrydex/lib/aliases.py ApiDate = Annotated[date, BeforeValidator(_slashes_to_dashes)]
src/scrydex/lib/aliases.py StrList = Annotated[ListOrEmpty[str], BeforeValidator(_str_to_list)]
src/scrydex/lorcana/params.py LorcanaCardParams abilities artists cost expansion expansion_sort_order fetched_at flavor_text id images ink_types keywords language language_code legalities lore_value name number printed_number rarity release_date rules source strength subtypes supertype variants version willpower
src/scrydex/lorcana/params.py LorcanaExpansionParams code fetched_at id language language_code logo name printed_total release_date total type
src/scrydex/mtg/params.py MTGCardParams artist color_identity colors expansion expansion_sort_order faces fetched_at id images keywords language language_code layout mana_cost mana_value name number power rarity rules rulings subtypes supertypes toughness type types variants
src/scrydex/mtg/params.py MTGExpansionParams block code fetched_at id is_foil_only is_online_only logo name release_date symbol total type
src/scrydex/one_piece/params.py OnePieceCardParams attribute colors cost counter expansion expansion_sort_order fetched_at id images language language_code life name number power printed_number printings rarity rarity_code rules subtypes tags type variants
src/scrydex/one_piece/params.py OnePieceExpansionParams fetched_at id language language_code logo name printed_total release_date total total_unique_variants type
src/scrydex/one_piece/params.py OnePieceProductParams description expansion expansion_sort_order id images name type variants
src/scrydex/pokemon/params.py PokemonCardParams abilities additional_numbers artist attacks converted_retreat_cost evolves_from expansion expansion_sort_order fetched_at flavor_text hp id images language language_code legalities name national_pokedex_numbers number printed_number rarity rarity_code regulation_mark resistances retreat_cost rules subtypes supertype translation types variants weaknesses
src/scrydex/pokemon/params.py PokemonExpansionParams code fetched_at id is_online_only language language_code logo name printed_total release_date series symbol total translation
src/scrydex/pokemon/params.py PokemonProductParams description expansion expansion_sort_order id images name type variants
src/scrydex/riftbound/params.py RiftboundCardParams artist domain domains effect energy expansion expansion_sort_order fetched_at flavor_text id images language language_code language_name might might_bonus name number origin power printed_number rarity release_date rules subtypes supertypes type variants
src/scrydex/riftbound/params.py RiftboundExpansionParams code fetched_at id language language_code logo name printed_total release_date total type
~~~

## Example imports by file

~~~
01_sdk_configuration.py from scrydex import Scrydex
01_sdk_configuration.py from scrydex.account import Plan
01_sdk_configuration.py from scrydex.config import ScrydexConfig, StorageConfig, ImagesConfig, WebhookConfig
02_retrieving_data.py from scrydex import ScrydexConfig, Scrydex
03_search_queries.py from scrydex import Scrydex, ScrydexConfig
03_search_queries.py from scrydex.utils import setup_logging
03_search_queries.py from scrydex.mtg import MTGExpansion
03_search_queries.py from scrydex.pokemon import Supertype
03_search_queries.py from scrydex.query import after, contains, startswith
04_error_handling.py from scrydex import ScrydexConfig, Scrydex
04_error_handling.py from scrydex.errors import ScrydexException, NotFoundError, AuthenticationError, AuthorizationError, CreditCapError, PlanAccessError
05_tcg_clients.py from scrydex import ScrydexConfig, LorcanaClient, PokemonClient, Scrydex
06_syncing_data.py from scrydex import Scrydex, ScrydexConfig
06_syncing_data.py from scrydex.errors import NotFoundError, UnsupportedLanguageError
06_syncing_data.py from scrydex.pokemon import Language
06_syncing_data.py from scrydex.utils import setup_logging
07_market_listings.py from scrydex import Scrydex, ScrydexConfig
07_market_listings.py from scrydex.errors import NotFoundError
07_market_listings.py from scrydex.pokemon import ListingSort
08_local_client.py from scrydex import ScrydexConfig, LocalScrydex, NotFoundError
10_type_library.py from scrydex import Scrydex
10_type_library.py from scrydex.gundam import ExpansionType as GundamExpansionType, CardType as GundamCardType
10_type_library.py from scrydex.riftbound import ExpansionType as RiftboundExpansionType, CardType as RiftboundCardType
11_base_models.py from scrydex import Scrydex
11_base_models.py from scrydex.lorcana import LorcanaExpansion, LorcanaModel
11_base_models.py from scrydex.pokemon import PokemonCard, PokemonModel
12_setup_logging.py from scrydex import Scrydex
12_setup_logging.py from scrydex.errors import NotFoundError
12_setup_logging.py from scrydex.events import PopulationUpdate
12_setup_logging.py from scrydex.utils import setup_logging
14_webhook_events.py from scrydex import Scrydex, PokemonClient, ScrydexConfig
14_webhook_events.py from scrydex.lib import TCG, PriceType
14_webhook_events.py from scrydex.events import Event, PriceUpdate, PopulationUpdate
~~~

Account read (self) -> 'AccountUsage'
