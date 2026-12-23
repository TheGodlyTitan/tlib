# Phase 2. Protect the public contract before renaming

Execute only phase 2 of the naming and visibility sweep. Start at the
repository root. Read [progress.md](../progress.md), the complete
[roadmap](../roadmap.md), [reviewed.md](../reviewed.md) and the matching
examples in [playground.py](../playground.py). Follow the roadmap's working
agreement, offline checks and handoff instructions.

## Incoming handoff

Phase 1 verified code-placement b63b8ec with only the pre-existing
.gitignore change and deleted code-placement progress file. Planning
evidence is ignored. Start by rerunning the surface command below and
comparing PACKAGES in tests/unit/test_surface.py to the nine rows here.
Read [baseline.md](../baseline.md) for exact identities, keyword groups,
signatures, example paths and historical deltas. [inventory.md](../inventory.md)
maps the risks to owners. The 58 surface cases passed. The full suite
passed 2,010 with two expected skips when pytest could use Windows Temp.

The current lists agree with db30089. No verified release artifact is
available offline. Local main 5d0bc5a still listed root Domain/DomainModel,
six game *Domain classes and five removed repositories. Keep these
questions open for the user. Do not silently reinstate them, remove
riftbound.Domain or treat documentation of unlisted prefixes as permission
to expand exports. Flag README usage() versus account.get_usage(), the
utils.setup_logging route and docs/models.md CardSupertype discrepancy.

### Exact phase 1 expectations

Use literal expectations in tests independent of live lists and ignored
files. Each row is sorted, with order outside the contract.

- scrydex (89) `APIError AccountUsage ApiDate AuthenticationError AuthorizationError CardCondition CardEntity CardImage CardMarketplace CardPrice CardVariant ConfigError Coverage CoverageRepository CreditCapError CurrencyCode DailyUsage EntityModel ExpansionEntity Feature GradeCount GradeValue GradingCompany GundamClient HTTPConfig ImageClient ImageError ImageSize ImageType ImagesConfig LibraryError ListingEntity LocalOnlyError LocalScrydex LorcanaClient MTGClient Marketplace ModelError ModelValidationError NotFoundError OnePieceClient Plan PlanAccessError PokemonClient PopulationReport PriceTrend PriceType ProductEntity PruneReport QueryError RateLimitError ResponseRepository RiftboundClient Scrydex ScrydexConfig ScrydexEnum ScrydexException ScrydexModel ScrydexStorage ServerError SharedModel StorageConfig StorageError StorageManager StorageMigrationError StorageRequiredError StorageStats StrList SyncResult TCG TCGModel TrendPeriod UnknownPlanError UnsupportedLanguageError UnsupportedResourceError WebhookConfig WebhookError WebhookSignatureError default_cache_dir events get_env_fallback gundam lorcana mtg one_piece pokemon query riftbound setup_logging`
- scrydex.events (10) `EVENT_NAMES Event EventDispatcher PopulationUpdate PriceUpdate ReadyEvent SIGNATURE_HEADER UnknownEvent WebhookReceiver parse_event`
- scrydex.gundam (20) `CardType Color EffectKeyword EffectTiming ExpansionType GundamCard GundamCardEffect GundamCardParams GundamCardVariant GundamClient GundamExpansion GundamModel GundamNamespace Language LanguageCode Rarity RarityCode Trait Variant Zone`
- scrydex.lorcana (20) `ExpansionType InkType Language LanguageCode LegalityFormat LegalityStatus LorcanaCard LorcanaCardAbility LorcanaCardKeyword LorcanaCardLegality LorcanaCardParams LorcanaCardVariant LorcanaClient LorcanaExpansion LorcanaModel LorcanaNamespace Rarity Subtype Supertype Variant`
- scrydex.mtg (18) `CardType Color ExpansionType Keyword Language LanguageCode Layout MTGCard MTGCardParams MTGCardRuling MTGCardVariant MTGClient MTGExpansion MTGModel MTGNamespace Rarity Supertype Variant`
- scrydex.one_piece (24) `Attribute CardType Color ExpansionType Language LanguageCode OnePieceCard OnePieceCardParams OnePieceCardVariant OnePieceClient OnePieceExpansion OnePieceModel OnePieceNamespace OnePieceProduct OnePieceProductPrice OnePieceProductVariant ProductCondition ProductType ProductVariant Rarity RarityCode Subtype Tag Variant`
- scrydex.pokemon (36) `EnergyType Language LanguageCode LegalityFormat LegalityStatus ListingSnapshot ListingSort ListingSource PokemonCard PokemonCardAbility PokemonCardAdditionalNumber PokemonCardAttack PokemonCardLegality PokemonCardModifier PokemonCardParams PokemonCardTranslation PokemonCardVariant PokemonClient PokemonExpansion PokemonExpansionTranslation PokemonListing PokemonModel PokemonNamespace PokemonProduct PokemonProductPrice PokemonProductVariant PokemonRepository ProductCondition ProductType ProductVariant Rarity RarityCode RegulationMark Subtype Supertype Variant`
- scrydex.query (19) `SearchResults SearchTerm Source after any_of before between contains endswith exact exists gt gte has_all lt lte missing none_of startswith`
- scrydex.riftbound (16) `CardType Domain ExpansionType Language LanguageCode Rarity RiftboundCard RiftboundCardParams RiftboundCardVariant RiftboundClient RiftboundExpansion RiftboundModel RiftboundNamespace Subtype Supertype Variant`

## Scope

`tests/unit/test_surface.py` and focused offline tests for supported behavior. Read all public namespace initializers.

Read the current inventory and original baseline beside progress.md.
Confirm phase 1 is complete. Update progress.md to active before work.
Log partial results and remaining paths after each coherent batch.

## Tasks

1. Compare the baseline with the README, runtime exports and existing tests. Trace the root, query, events and every game. Distinguish supported imports from incidental bindings. Record any divergence before changing expectations.

2. Extend existing tests only where coverage is missing. Protect against missing and duplicate bindings, accidental additions, broken aliases and removals using independent expectations. Preserve game-specific Rarity types, shared enum identity, exception imports and the existing vision import boundary. PACKAGES omits scrydex.events. Include it. Check all six client aliases, the four shared Language/LanguageCode bindings and both distinct LegalityFormat types. Preserve the existing four-game vision dependency check and cold root import.

3. Cover public SDK types inside annotations and representative constructors, keywords, returned objects and extension points. Keep assumptions about implementation types out of compatibility tests. Use existing parametrization where practical. _owned currently checks game BaseModel fields by name. Check identity and review TypedDict expansion references, TYPE_CHECKING callback aliases and inherited methods separately. Consult tests/unit/core/test_tcg_clients.py, tests/unit/events/test_dispatch.py and tests/unit/account/test_namespace.py before adding cases.

4. For an existing defect, record the failing example and assign the fix and regression test together to the owning phase. Avoid leaving new failing tests between phases.

## Verification

Run `.venv/Scripts/python.exe -m pytest tests/unit/test_surface.py -q` and each changed test module. Verify all nine namespaces in new interpreters using the runtime probe in [scans.md](../scans.md). Demonstrate that the comparison detects a removed name using a temporary in-memory example. Confirm baseline differences have a ruling.

Record exact commands and outcomes in progress.md. Reconcile this scope
with the inventory. For partial or blocked work, keep the resume link on
this phase and record the exact next action. Leave later phases pending.

## Handoff to phase 3

Open and edit [phase 3](phase-3.md) before marking this phase done.
Verify its paths, symbols, assumptions and tests against the current tree.
Repair stale instructions in place and replace its incoming handoff even
if the rest still fits. List protected paths and identity checks for phase 3, especially shared types and any compatibility aliases.

Record the prompt edits and final checkpoint in [progress.md](../progress.md).
Mark phase 2 done and phase 3 ready, move the resume link to phase 3,
and stop. Do not start the successor in this thread.
