[2026-11-01 18:30:07] `icollect.utils.logging.config` - Updated `LoggingConfig` Level names resolve to `int` at load through `LogLevel`, raising on an unknown name
[2026-11-01 18:30:07] `icollect.utils.logging.setup` - Fixed `configure_logging` Root logger was pinned to DEBUG, so `level` never applied to any logger
[2026-11-01 18:30:08] `config.logging` - Fixed `modules` Keys carried an `icollect.` prefix `__name__` never produces, so 32 of 37 addressed nothing
[2026-11-01 18:30:08] `tests.unit.utils.logging` - Created `test_config` Guards that every project `modules` key names an importable module
[2026-11-01 18:30:08] `tests.unit.config.test_loaders` - Updated `test_from_dict_builds_a_config_with_no_file_on_disk` Asserted `logging.level` was the string `INFO`, now the resolved `int`
[2026-11-01 18:43:40] `config.logging` - Updated `handlers` Console to INFO, file to DEBUG, `level` to DEBUG, so startup detail reaches the file alone
[2026-11-01 18:43:41] `icollect.database.engine` - Updated `Database` Connect, create-tables and schema-verify records demoted to DEBUG
[2026-11-01 18:43:41] `icollect.database.migrate` - Updated `run_migrations` Start, forwarded `alembic: %s` output and up-to-date records demoted to DEBUG
[2026-11-01 18:43:41] `icollect.content.manager` - Updated `ContentManager` Sync start record demoted to DEBUG
[2026-11-01 18:43:42] `icollect.cache.store` - Updated `log_summary` The `[CATALOG CACHE]` block demoted to DEBUG, fences and size measurement included
[2026-11-01 18:43:42] `icollect.pools.manager` - Updated `PoolManager` Build start and build summary records demoted to DEBUG
[2026-11-01 18:43:42] `icollect.pools.builder` - Updated `PoolBuilder` Per-pool `[POOL]` summary in `_summarize` demoted to DEBUG
[2026-11-01 18:43:42] `icollect.pools.reports.reporter` - Updated `PoolReporter` Per-pool generated-report record demoted to DEBUG
[2026-11-01 18:43:43] `icollect.bot.extensions` - Updated `ExtensionLoader` Discovery count and per-extension load records demoted to DEBUG
[2026-11-01 18:43:43] `icollect.bot.icons.registry` - Updated `IconRegistry` Icon load and coverage summary records demoted to DEBUG
[2026-11-01 18:43:43] `icollect.bot.commands` - Updated `CommandSyncer` Per-guild and global sync records demoted to DEBUG
[2026-11-01 18:43:44] `icollect.bot.client` - Updated `setup_hook` Version banner record demoted to DEBUG
[2026-11-01 18:43:51] `tests.unit.cache.test_integrity` - Updated `test_the_summary_logs_without_error` Captured at INFO, which the demoted `[CATALOG CACHE]` block no longer reaches
[2026-11-01 18:43:52] `tests.unit.pools.test_builder` - Updated `test_the_build_summary_reports_counts_and_odds` Captured at INFO, with two sibling absence assertions passing vacuously
[2026-11-01 18:43:52] `tests.unit.pools.test_manager` - Updated `test_the_build_logs_what_it_built` Captured at INFO, which the demoted build summary no longer reaches
[2026-11-02 05:55:49] `docs.prompts` - Created `phase3_prompt.md` Handoff for the logging proposal phase 3, with the corrected test baseline
[2026-11-02 06:34:20] `config.cache` - Removed `log_summary` Verbosity is a level in `config/logging.yml`, not a per-domain boolean
[2026-11-02 06:34:20] `config.pools` - Removed `log_build_summary` Verbosity is a level in `config/logging.yml`, not a per-domain boolean
[2026-11-02 06:34:21] `config.content` - Removed `log_level` A level spelled as an int; `content.manager` carries its own level now
[2026-11-02 06:34:21] `config.database` - Removed `sync` Dead block, `DatabaseConfig` never declared it; header no longer claims sync config
[2026-11-02 06:34:21] `icollect.cache.config` - Updated `CacheConfig` Dropped `log_summary`
[2026-11-02 06:34:21] `icollect.pools.config.pools` - Updated `PoolsConfig` Dropped `log_build_summary`
[2026-11-02 06:34:22] `icollect.content.config` - Updated `ContentConfig` Dropped `log_level`, and the `logging` import it was the only use of
[2026-11-02 06:34:22] `icollect.cache.builder` - Updated `CacheBuilder` Dropped `log_summary`; `CacheStore.log_summary` is called unconditionally
[2026-11-02 06:34:22] `icollect.pools.builder` - Updated `PoolBuilder` Dropped `log_build_summary`; `_summarize` is called unconditionally
[2026-11-02 06:34:23] `icollect.pools.manager` - Updated `build` No longer threads `log_build_summary` into `PoolBuilder`
[2026-11-02 06:34:23] `icollect.content.manager` - Updated `_log` Per-entity progress at DEBUG instead of the removed `config.log_level`
[2026-11-02 06:34:23] `icollect.__main__` - Updated `_build_cache` No longer threads `log_summary` into `CacheBuilder`
[2026-11-02 06:34:24] `icollect.api.core` - Updated `rebuild_cache` No longer threads `log_summary` into `CacheBuilder`
[2026-11-02 06:34:24] `icollect.pools` - Updated `README.md` Dropped the `log_build_summary` row from the configuring table
[2026-11-02 06:34:35] `tests.unit.api.dailies` - Updated `store` Dropped the `log_summary` kwarg from the `CacheBuilder` call
[2026-11-02 06:34:35] `tests.unit.api.grading` - Updated `store` Dropped the `log_summary` kwarg from the `CacheBuilder` call
[2026-11-02 06:34:36] `tests.unit.bot.cogs.binder` - Updated `store` Dropped the `log_summary` kwarg from the `CacheBuilder` call
[2026-11-02 06:34:36] `tests.unit.bot.cogs.dailies` - Updated `store` Dropped the `log_summary` kwarg from the `CacheBuilder` call
[2026-11-02 06:34:36] `tests.unit.bot.cogs.draw` - Updated `store` Dropped the `log_summary` kwarg from the `CacheBuilder` call
[2026-11-02 06:34:37] `tests.unit.bot.cogs.grading` - Updated `store` Dropped the `log_summary` kwarg from the `CacheBuilder` call
[2026-11-02 06:34:37] `tests.unit.bot.cogs.wishlist` - Updated `store` Dropped the `log_summary` kwarg from the `CacheBuilder` call
[2026-11-02 06:34:37] `tests.unit.pools` - Updated `conftest.py` Dropped `log_summary` from the `store` fixture and `log_build_summary` from the `config` factory
[2026-11-02 06:34:37] `tests.unit.cache` - Updated `conftest.py` Dropped `log_summary` from the `settings` and `lenient_settings` fixtures
[2026-11-02 06:34:38] `tests.unit.cache.test_integrity` - Removed `log_summary` Dropped from three build dicts; `store.log_summary` is still called directly
[2026-11-02 06:34:38] `tests.unit.pools.test_builder` - Removed `test_the_summary_can_be_switched_off` Pinned a flag that no longer exists; the summary is unconditional
[2026-11-02 06:34:38] `tests.unit.pools.test_config` - Updated `test_the_root_config_defaults_to_no_pools` Dropped the `log_build_summary` assertion, which pinned a removed field
[2026-11-02 06:34:39] `skills.icollect-run` - Fixed `build_env` Threaded a removed `cache_config.log_summary`, named `LevelsCogConfig` where the module imports `LevelingCogConfig`, and loaded `config/discord/levels.yml` and `config/api/levels.yml`, both renamed to `leveling.yml`
[2026-11-02 06:47:09] `docs.prompts` - Created `phase4_prompt.md` Handoff for the logging proposal phase 4, with the re-verified call sites and the `git stash` trap
[2026-11-02 07:07:37] `icollect.api.accounts.service` - Updated `AccountService` Moved `unban`, `force_delete` and `force_restore` from WARNING to INFO; a successful admin action is the audit trail, not a problem report
[2026-11-02 07:07:38] `icollect.bot.client` - Updated `BotClient` Moved the `on_app_command_completion` record from DEBUG to INFO; it is the one record of what a player did
[2026-11-02 07:07:38] `icollect.bot.icons.registry` - Updated `IconRegistry` Moved the `get` and `get_enum` fallback records from WARNING to DEBUG; both fire per lookup, so one missing icon warned once per embed drawn
[2026-11-02 07:07:38] `icollect.bot.icons.registry` - Updated `load` Added a WARNING naming the domains when `IconCoverage.missing_count` is non-zero, so `IconsConfig.on_missing: "warn"` logs what it documents
[2026-11-02 07:07:38] `icollect.api.draw.service` - Updated `DrawService` Moved the `draw_specific` grant record from INFO to DEBUG; it states an intention that `_commit` already records the outcome of
[2026-11-02 07:07:39] `tests.unit.bot.test_icons` - Created `test_a_missing_member_warns_once_naming_its_domain` Pins the coverage WARNING as one record per load, naming its domain
[2026-11-02 07:14:59] `docs.prompts` - Created `phase5_prompt.md` Handoff for the logging proposal phase 5, with the seven gaps between its Work text and the tree, and the `propagate` question to settle first
[2026-11-02 07:40:57] `icollect.utils.logging.startup` - Created `StartupReport` Collects a label, status and detail per boot step and renders the one startup block
[2026-11-02 07:40:57] `icollect.utils.logging.formatters` - Created `BannerFormatter` Returns `record.getMessage()` unchanged, so the block prints with no timestamp or level prefix
[2026-11-02 07:40:58] `icollect.utils.logging.setup` - Updated `configure_logging` Added `_setup_startup_handler`, attaching a `BannerFormatter` stream handler to the `startup` logger with `propagate = False`
[2026-11-02 07:40:58] `icollect.utils.logging` - Updated `__init__.py` Re-exports `StartupReport`
[2026-11-02 07:40:58] `icollect.__main__` - Updated `startup` Threads a `StartupReport` through the pipeline and emits the block from the `except` when a step raises
[2026-11-02 07:40:58] `icollect.__main__` - Updated `_init_database` Records the database step as `len(Base.metadata.tables)`; the `auto_migrate` skip moved to DEBUG
[2026-11-02 07:40:59] `icollect.__main__` - Updated `_sync_content` Records the content step from `SyncReport.total_synced`, or `skipped` when `on_startup` is false
[2026-11-02 07:40:59] `icollect.__main__` - Updated `_build_cache` Records the catalog step from `len(store.cards)` and `len(store.prints)`
[2026-11-02 07:40:59] `icollect.__main__` - Updated `_build_pools` Records the pool step from `PoolManager.pool_count`
[2026-11-02 07:41:11] `icollect.bot.client` - Renamed `_version_banner` Now `_version_listing`, without the `iCollect <version>` header the report header carries
[2026-11-02 07:41:11] `icollect.bot.client` - Updated `BotClient` Takes a `StartupReport`, held as `_report` for `setup_hook` to record into
[2026-11-02 07:41:12] `icollect.bot.client` - Updated `setup_hook` Records the extension, icon and command steps, then emits the report; dropped the "Running setup_hook..." progress record
[2026-11-02 07:41:12] `icollect.bot.client` - Updated `on_ready` Dropped "Bot is ready!", which the report footer replaces
[2026-11-02 07:41:12] `icollect.api.core` - Updated `start_jobs` Returns how many jobs were registered, which nothing else exposes for the startup report
[2026-11-02 07:41:13] `tests.unit.utils.logging` - Created `test_startup.py` Four tests over `StartupReport`: the failure mark in position, the failed footer, every recorded label, and the colour-gated wordmark
[2026-11-03 08:07:59] `tests.unit.bot.cogs.grading` - Fixed `test_history_page` Three tests asserted a draft presentation `GradingHistoryEmbed` never shipped, red since v0.25.2
[2026-11-03 08:13:44] `docs.prompts` - Created `testing-phase-02.md` Phase 2 prompt: `pytest-cov`, the four markers, the `pytest_collection_modifyitems` tier hook and its guard
[2026-11-03 08:34:54] `pyproject.toml` - Updated `project.optional-dependencies` Added `pytest-cov` to the dev extra, so the suite can report coverage
[2026-11-03 08:34:54] `pyproject.toml` - Updated `tool.pytest.ini_options` Registered the `unit`, `integration`, `slow` and `flow` markers, which `--strict-markers` requires before anything applies one
[2026-11-03 08:34:54] `tests` - Updated `conftest.py` Added `pytest_collection_modifyitems`, which marks each test `integration` or `unit` by whether it resolves `session` or `engine`, adds `slow` to `test_migrations.py`, and fails the run on a hand-written `unit` that reaches the database
[2026-11-03 08:34:54] `docs.testing` - Created `coverage-baseline.md` First coverage measurement: 84% with `--cov-branch` over 18564 statements
[2026-11-03 09:22:58] `tests` - Moved `unit` Every suite up one level, so `tests/unit/api/accounts/` is now `tests/api/accounts/`, leaving the `unit` marker as the only thing that names a tier
[2026-11-03 09:22:58] `tests` - Updated `tests.unit` The package segment dropped from 66 imports across 29 modules, reaching `database.factories`, `database.helpers`, `fakes` and the draw and accounts conftests
[2026-11-03 09:22:58] `tests` - Updated `parents` Nineteen modules walk `Path(__file__).parents[N]` to the repository root, each one index shallower now a directory level is gone
[2026-11-03 09:22:58] `tests` - Updated `README.md` The two `tests/unit/` paths rewritten, along with 17 comment and docstring mentions across the `api` and `bot` suites and `fakes.py`
[2026-11-03 09:22:59] `skills.icollect-testing` - Updated `SKILL.md` Fifteen `tests/unit/` paths rewritten, so where a test goes is `tests/<package>/`
[2026-11-03 09:22:59] `skills.icollect-run` - Updated `SKILL.md` Two `tests/unit/` paths rewritten, and two more in `driver.py`
[2026-11-03 09:22:59] `skills.icollect-changelog` - Updated `SKILL.md` The test module example is now `tests.accounts`, which the flatten left it as
[2026-11-03 09:22:59] `docs` - Updated `handoff.md` Thirty `tests/unit/` paths rewritten, so the recorded file lists still resolve
[2026-11-03 10:16:10] `tests.conftest` - Created `import_deltas` Session-scoped module-delta map from one subprocess, replacing 42 cold interpreters
[2026-11-03 10:16:10] `tests.bot.test_extension_root_imports` - Updated `test_a_cog_root_imports_no_bot_module_of_its_own` Reads `import_deltas` instead of spawning its own interpreter per cog
[2026-11-03 10:16:10] `tests.test_api_is_client_free` - Updated `test_the_module_imports_with_no_discord_in_sys_modules` Reads `import_deltas`, and `_discord_modules` with its `PROBE` is gone
[2026-11-03 10:16:11] `tests.api.accounts.test_package` - Updated `test_importing_the_package_pulls_in_no_cog_or_bot_module` Reads `import_deltas`, as does `test_the_package_needs_no_cog_framework`
[2026-11-03 10:16:11] `tests.api.leveling.test_package` - Updated `test_importing_the_package_pulls_in_no_discord_at_all` Reads `import_deltas`, as does `test_importing_the_package_pulls_in_no_cog_or_bot_module`
[2026-11-03 10:16:11] `tests.api.test_core` - Updated `test_importing_the_api_pulls_in_no_discord_at_all` Kept its real subprocess as the cross-check on the batched map, with the reason in its docstring
[2026-11-03 16:59:45] `tests.database` - Updated `test_migrations` Prebuilt each state once per session through `make_state` and copied it per test, 151s to 91s
[2026-11-03 17:15:20] `docs.testing` - Created `carry-forward.md` Exclusions, open questions and lessons each testing-upgrade phase thread needs, companion to `docs/prompts/testing-phase.md`
[2026-11-03 18:04:56] `docs.prompts` - Created `testing-phase-07.md` Phase 7 prompt: `pytest-xdist` in the dev extra, `-n auto` against serial over both tiers, the distribution mode, and `-n auto` on the pull request job
[2026-11-03 18:35:33] `github.workflows` - Created `tests.yml` Phase 3 of the testing upgrade: `-m unit` on every push, the full suite on a pull request into main
[2026-11-03 18:35:33] `tests.conftest` - Updated `engine` Session-scoped with the schema built once, `StaticPool` holding one `:memory:` connection open
[2026-11-03 18:35:33] `tests.conftest` - Updated `session` Joins an outer transaction with `join_transaction_mode="create_savepoint"`, rolled back per test
[2026-11-03 18:35:40] `tests.database.test_schema` - Fixed `engine` Nine tests dropped columns and tables from the session-scoped engine, which nothing put back; the module owns a function-scoped one now
[2026-11-03 18:35:41] `tests.api.test_core` - Fixed `engine` Its own sessionmaker committed through the session-scoped engine, so rows outlived the test and the next collided on `series.name`
[2026-11-03 18:35:41] `tests.api.test_core` - Updated `flow` Marked the three `resync_content` tests, which sync the shipped catalog and cost 85s of the suite
[2026-11-03 18:38:47] `docs.testing` - Updated `carry-forward.md` Closed open questions 1 and 8, added the engine-ownership lesson and the `flow` tier floor, refreshed the gate figures
[2026-11-03 18:38:47] `docs.prompts` - Updated `testing-phase-07.md` Gate moved off the two ignores onto a green suite, and the 30s target onto `-m "not flow"`
[2026-11-03 18:53:50] `docs.prompts` - Created `testing-phase-08.md` Phase 8 group 1, `ContentManager.sync()`, against a catalog in `tmp_path` rather than the shipped one
[2026-11-04 09:15:54] `tests.startup` - Created `test_pipeline.py` The five boot helpers driven through their parameters against a `FakeReport`: the `auto_migrate` branch, the sync detail, and each step that records `False` and reraises
[2026-11-04 09:15:54] `tests.startup` - Created `test_startup.py` `startup()` itself: the five labels in pipeline order, a failed phase stopping the ones after it, a failed `_sync_content` not stopping any, and `report.emit()` before the raise leaves
[2026-11-04 09:15:55] `docs.testing` - Updated `carry-forward.md` Added the wiring-seam and `from icollect import __main__` lessons, the `test_short_imports.py` trap, open questions 10 and 11, and the group 2 gate figures
[2026-11-04 14:35:27] `docs.prompts` - Created `testing-phase-08c.md` Phase 8 group 3, promoting `driver.py` into `tests/flows/` with assertions, one set of Discord doubles, and the `flow` tier fixed at the hook
[2026-11-04 15:21:38] `tests.flows` - Created `conftest.py` The boot: one session-scoped `ContentManager.sync()` over the shipped catalog into a file each test copies, plus `Env` over the real `iCollectAPI` and the accounts suite's Discord doubles
[2026-11-04 15:21:38] `tests.flows` - Created `test_boot.py` The real pipeline asserted: a clean sync, every `ContentScope` written, the cache counts matching the rows, no orphan print, and every pool drawing from prints the catalog holds
[2026-11-04 15:21:39] `tests.flows` - Created `test_accounts.py` `/start`, the delete modal and `/restore` through the cog the extension's own `setup` registers, each read back on a session the commit did not happen on
[2026-11-04 15:21:39] `tests.flows` - Created `test_draw.py` Three seeded `DrawService.draw()` calls, the `DrawFlushJob` that writes their log rows, `/level` rendering the XP they earned, and an unlock surviving a retuned curve
[2026-11-04 15:21:52] `tests` - Updated `pytest_collection_modifyitems` A `flow` test no longer gets `unit`, so a full catalog sync stopped being queued for every push
[2026-11-04 15:21:52] `icollect-run` - Deleted `driver.py` Promoted into `tests/flows/`, where it asserts; three of its four steps had rotted against production signatures unnoticed
[2026-11-04 15:21:53] `icollect-run` - Updated `SKILL.md` Points at `tests/flows/` instead of the deleted driver, and records the buffered draw log and the `AccountsAPIConfig` the driver mis-passed
[2026-11-04 15:21:53] `docs.testing` - Updated `carry-forward.md` Closed question 9 and the stale driver trap, added questions 12 and 13, the shared-sync and extension-`setup` lessons, and the group 3 gate figures
[2026-11-04 16:16:33] `docs.prompts` - Created `testing-phase-08d.md` Phase 8 group 4, scoped by measurement to `api/catalog` and `api/analytics` rather than the nine directories the proposal named
[2026-11-04 17:02:03] `tests.api.catalog` - Created `tests/api/catalog/` CatalogService and CardQuery: the three `*_in_database` reads, `find_cards` paging and filter translation, `as_filters` and `describe`
[2026-11-04 17:02:03] `tests.api.analytics` - Created `tests/api/analytics/` GameAnalyticsService: `database_stats`, `account_stats`, `economy_stats`, `content_stats` and `draw_stats`, none of which any test had called
[2026-11-04 17:02:04] `docs.testing` - Updated `carry-forward.md` Closed question 4 on the measurement, added questions 14 and 15, the missing-directory and uncalled-method lessons, and the group 4 gate figures
[2026-11-04 17:02:25] `tests.api.analytics` - Added `xfail markers` Two strict xfails record live bugs instead of fixing them: `content_stats` reaching `_catalog_counts`, which lives on `bot.admin.ProcessStats`, and `_pragma_text` raising `ResourceClosedError` past its own guard
[2026-11-04 17:16:38] `docs.prompts` - Created `testing-phase-07.md` Phase 7 reframed by measurement: `pytest-xdist` is already installed and `-n auto` already green, so the work is the distribution mode and the 30s floor
[2026-11-04 20:12:28] `github.workflows` - Updated `tests.yml` Both jobs run `-n auto`: the full suite at 297s serial against 133s over twelve workers, and `-m unit` at 118s against 58s
[2026-11-04 20:12:28] `pyproject.toml` - Updated `addopts` `-n auto` deliberately left out, since each worker rebuilds the session-scoped fixtures its own tests touch and `tests/flows/` costs 76s that way against 28s serial
[2026-11-04 20:12:28] `docs.testing` - Updated `carry-forward.md` Closed question 6 at a measured 51s floor, moved the coverage floor to 85, added the worker-count curve, the `--dist` grid and the Phase 7 gate figures
[2026-11-04 21:58:12] `docs.prompts` - Created `testing-phase-09.md` Phase 9: the README tree still rooted at `tests/unit/`, the tier hook, the `flow` marker and the engine contract undocumented, and question 2 on mechanising the 85% floor
[2026-11-04 21:58:12] `docs.testing` - Updated `carry-forward.md` Added open questions 16 on the local worker count and 17 on the `deselected` count xdist drops
[2026-11-04 22:22:40] `tests.content` - Created `test_sync.py` ContentManager.sync() against a catalog in `tmp_path`: a fresh sync, a second that changes nothing, print ID reuse across a resync, and a card added or dropped from the YAML
[2026-11-04 22:22:40] `tests` - Updated `README.md` Tree block rebuilt without the `tests/unit/` root, plus the tier hook, the `flow` marker, the engine and session contract, and `import_deltas`
[2026-11-04 22:22:40] `icollect-testing` - Updated `SKILL.md` Added the tier and marker rules, the `engine` shadowing exception, `markers` and the absent `-n auto`, and dropped the directory count
[2026-11-04 22:22:41] `github.workflows` - Updated `tests.yml` The full-suite job enforces the 85% branch floor with `--cov-fail-under`, measured at 85.05%
[2026-11-04 22:26:01] `docs.testing` - Updated `carry-forward.md` Closed questions 2, 11, 16 and 17 and the README drift trap, added the skill-count, coverage-placement and document-probe lessons, the missing `icollect-readme` exclusion, and the Phase 9 gate figures
[2026-11-04 23:06:56] `docs.testing` - Updated `carry-forward.md` Closed questions 3, 7, 10, 12, 13 and 15 on repo evidence, escalated 5 and 14 to the owner, and added the close-out gate
[2026-11-04 23:06:56] `docs.testing` - Moved `agent-reference.md` Retired to `.archive/docs/testing/`; it described `features/`, `run_bot.py`, `extensions/` and `RegistrationService`, none of which exist
[2026-11-04 23:06:56] `docs.testing` - Updated `coverage-baseline.md` Stamped as the 2026-11-03 baseline, with the suite now at 85.05% over 2424 missed against its own 84% over 2692
[2026-11-04 23:06:56] `docs.proposals` - Updated `testing-upgrade-proposals.md` Roadmap marked shipped in §4, and §5 pointed at `carry-forward.md` section 3 as the live question list
[2026-11-05 00:59:12] `icollect.database.models` - Renamed `Card` Now `CardRow`, freeing `Card` for the `api/content` catalog model
[2026-11-05 00:59:13] `icollect.database.models` - Moved `card_print.py` Now `print.py`, holding `PrintRow` in place of `CardPrint`
[2026-11-05 00:59:13] `icollect.database.models` - Moved `card_series.py` Now `series.py`, holding `SeriesRow` in place of `CardSeries`
[2026-11-05 00:59:13] `icollect.database.models` - Moved `series_expansion.py` Now `expansion.py`, holding `ExpansionRow` in place of `SeriesExpansion`
[2026-11-05 00:59:13] `icollect.database.models` - Moved `expansion_set.py` Now `set.py`, holding `SetRow` in place of `ExpansionSet`
[2026-11-05 00:59:14] `icollect.database.models` - Updated `__init__.py` Card Content block reordered down the hierarchy, from `SeriesRow` to `PrintRow`
[2026-11-05 00:59:14] `icollect.database.repositories` - Updated `content` The six content repositories, `history.draw` and `repository` take the `<Entity>Row` names
[2026-11-05 00:59:14] `icollect.cache` - Updated `builder` Row docstrings and the five `Cached*` model summaries name the `<Entity>Row` classes
[2026-11-05 00:59:15] `icollect.api.catalog` - Updated `service` Takes `CardRow`; `find_cards` returns `tuple[list[CardRow], int]`
[2026-11-05 00:59:15] `icollect.bot.ui` - Updated `catalog` The finder page, its embed, the result select and the view take `CardRow`
[2026-11-05 00:59:15] `tests.database` - Updated `factories` build_card returns `CardRow`; the `database.models` import lists reordered longest-first
[2026-11-05 00:59:15] `tests.database` - Updated `conftest` Row makers and single-row fixtures take the `<Entity>Row` names
[2026-11-05 00:59:16] `README.md` - Updated `database` The catalog chain and the `SeriesRepository` example name the `<Entity>Row` classes
[2026-11-05 00:59:16] `docs.branches` - Created `carry-forward.md` Phase 1 landed, open question 3 answered no, and questions 9 and 10 raised
[2026-11-05 00:59:16] `docs.branches` - Created `agent-reference.md` Occurrence counts, the seven import sites, the proving greps and two rename traps
[2026-11-05 08:11:15] `icollect.api.content` - Created `api/content/` The catalog moves onto the Service stratum; `catalog/` is the read half, `sync/` arrives in phase 3
[2026-11-05 08:11:15] `icollect.api.content.catalog` - Moved `icollect/cache/` store, builder, index, config, errors and models by `git mv`, so blame follows
[2026-11-05 08:11:16] `icollect.api.content.catalog.store` - Renamed `CacheStore` Now `Catalog`, naming the content rather than the storage strategy
[2026-11-05 08:11:16] `icollect.api.content.catalog.builder` - Renamed `CacheBuilder` Now `CatalogBuilder`, keyword-only signature unchanged
[2026-11-05 08:11:16] `icollect.api.content.catalog.models` - Renamed `Cached` The six models are now `Card`, `Print`, `Set`, `Expansion`, `Series` and `Category`
[2026-11-05 08:11:17] `icollect.api.content.catalog.config` - Renamed `CacheConfig` Now `CatalogConfig`, same four fields
[2026-11-05 08:11:17] `icollect.api.content.catalog.errors` - Renamed `CacheError` Now `CatalogBuildError`, with `CacheIntegrityError` now `CatalogIntegrityError`; `CatalogError` stays taken by `api.catalog`
[2026-11-05 08:11:17] `icollect.cache` - Deleted `icollect/cache/` Open question 1 defaulted to deletion; `Index`, `SearchIndex` and `normalise` had no consumer outside it
[2026-11-05 08:11:35] `icollect.api.core` - Updated `iCollectAPI` Takes `CatalogBuilder` and `Catalog` from `.content`; the `cache` attribute and the nine `cache=` keywords keep their names
[2026-11-05 08:11:36] `icollect.pools` - Updated `TYPE_CHECKING` `manager`, `config.filter` and `rates.walker` name `api.content`, the one upward import in the project
[2026-11-05 08:11:36] `icollect.pools` - Updated `README.md` Records the type-only Service-stratum exception, and reads `api/content/` in place of `cache/`
[2026-11-05 08:11:36] `icollect.api.content` - Moved `README.md` Was `cache/README.md`; drops the positional `CatalogBuilder` call that raised `TypeError`, the missing `archive/cache/v1/` path and the `V3_NOTES.md` that lives in `docs/ideas/`
[2026-11-05 08:11:37] `icollect.api.catalog` - Fixed `__init__.py` Claimed to read `icollect.cache`, which it never imported and which no longer exists
[2026-11-05 08:11:37] `config.logging` - Updated `modules` `cache`, `cache.builder` and `cache.store` are logger names, now `api.content.catalog` and its two submodules
[2026-11-05 08:11:37] `tests.api.content.catalog` - Moved `tests/cache/` All 83 tests, module split and names unchanged
[2026-11-05 08:11:38] `tests.bot.cogs.admin` - Renamed `Card` The `Card`, `Print` and `Cache` doubles in `test_analytics` and `test_simulator` are now `FakeCard`, `FakePrint` and `FakeCatalog`
[2026-11-05 08:11:38] `tests.startup` - Renamed `FakeCacheStore` Now `FakeCatalog`, with `FakeCacheBuilder` and `ExplodingCacheBuilder` now `FakeCatalogBuilder` and `ExplodingCatalogBuilder`
[2026-11-05 08:11:38] `tests.startup` - Fixed `monkeypatch.setattr` Five calls patched `main.CacheBuilder` by name, which after the rename would have bound a new attribute and run the real builder
[2026-11-05 08:11:38] `tests.api.content.catalog` - Fixed `test_integrity` `caplog.at_level` named the `cache.store` logger, which captures nothing once the module moved
[2026-11-05 08:11:39] `tests` - Updated `_FLOOR` Dropped `cache`, which the batched import probe imports for real; `PROMOTED` gained `content`
[2026-11-05 08:11:39] `tests` - Updated `README.md` Tree moves the cache suite under `api/content/`, and the three externally documented suites name the catalog
[2026-11-05 08:11:39] `CLAUDE.md` - Updated `directory map` Lost the `cache/` line, gained `api/content/`, and `pools/` no longer draws subsets "from cache"
[2026-11-05 08:11:40] `icollect-run` - Updated `SKILL.md` Gotchas named `CacheStore`, `CacheBuilder`, `CachedCard` and `CachedPrint`, none of which resolve
[2026-11-05 08:11:40] `docs.branches` - Updated `carry-forward.md` Phase 2 landed, open questions 1 and 2 answered on the defaults, and questions 11 and 12 raised
[2026-11-05 08:11:40] `docs.branches` - Updated `agent-reference.md` Phase 2 counts, the 100 import sites, the four traps no gate grep catches, and the composite-token sweep to run before a rename
[2026-11-05 08:44:30] `docs.prompts` - Created `content-phase-03.md` Phase 3 scoped by measurement: 12 import sites, the `ContentConfig` name reused rather than renamed, and the config field move under `api:` the proposal only shows as YAML
[2026-11-05 09:32:31] `icollect.api.content` - Moved `sync` The `icollect.content` package, moved in whole beside `catalog`
[2026-11-05 09:32:31] `icollect.api.content` - Renamed `ContentSync` Was `ContentManager`; it syncs and manages nothing
[2026-11-05 09:32:31] `icollect.api.content.sync.config` - Renamed `SyncConfig` Was `ContentConfig`, whose name the composite now carries
[2026-11-05 09:32:32] `icollect.api.content.config` - Created `ContentConfig` Holds `sync` and `catalog`; `CatalogConfig` moved up beside it
[2026-11-05 09:32:32] `icollect.api.content.errors` - Updated `ContentError` Now the package root, with `CatalogBuildError` subclassing it
[2026-11-05 09:32:32] `icollect.api.content.catalog` - Deleted `errors` Merged into the package root alongside the sync tree
[2026-11-05 09:32:32] `icollect.api.config` - Updated `APIConfig` Added required `content`, the one section that is not optional
[2026-11-05 09:32:33] `icollect.config` - Updated `ICollectConfig` Dropped `content` and `cache`; `api` is required for carrying them
[2026-11-05 09:32:33] `config.api.content` - Created `content.yml` Merges `content.yml` and `cache.yml` under `sync` and `catalog`
[2026-11-05 09:32:33] `config.icollect` - Updated `icollect.yml` Dropped `content` and `cache`; `api.content` names the merged file
[2026-11-05 09:32:34] `config.logging` - Updated `modules` Keyed `api.content.sync` and `api.content.sync.manager` on the moved loggers
[2026-11-05 09:32:34] `tests.api.content.sync` - Moved `test_sync` Was `tests/content/`, beside the catalog suite it is now a sibling of
[2026-11-05 09:32:34] `icollect.content` - Deleted `content` Both halves of the pipeline live under `icollect.api.content`
[2026-11-05 09:32:34] `icollect.api.content` - Updated `README.md` Merged the two halves, restating the one-way guarantee per half
[2026-11-05 19:57:34] `icollect.api.content.provider` - Created `ContentProvider` Holds the live catalog, `build`, `publish` and `sync`, and the only unpacking of `CatalogConfig`
[2026-11-05 19:57:34] `icollect.api.content` - Updated `__init__` Re-exports `ContentProvider`
[2026-11-05 19:57:35] `icollect.api.core` - Renamed `cache` Now `content`, a `ContentProvider`; the six providers read `content.catalog`
[2026-11-05 19:57:35] `icollect.api.core` - Renamed `rebuild_cache` Now `rebuild_catalog`, publishing the catalog and the pools together
[2026-11-05 19:57:35] `icollect.api.core` - Deleted `resync_content` Moved to `ContentProvider.sync`, which takes the caller's session
[2026-11-05 19:57:36] `icollect.__main__` - Updated `startup` Builds one `ContentProvider`; `_sync_content` and `_build_cache` go through it
[2026-11-05 19:57:36] `icollect.bot.client` - Renamed `cache` Now `content`, forwarding to the provider; the setter is gone with it
[2026-11-05 19:57:36] `icollect.bot.admin.operations` - Renamed `resync_content` Now `sync_content`, syncing through `bot.content` over its own session
[2026-11-05 19:57:37] `icollect.bot.admin.operations` - Renamed `rebuild_cache` Now `rebuild_catalog`, titled Catalog Rebuild
[2026-11-05 19:57:37] `icollect.bot.admin.process_stats` - Updated `ProcessStats` Reads `bot.content.catalog` for the size, build time and five counts
[2026-11-05 19:57:37] `icollect.bot.ui.views.admin` - Renamed `rebuild_cache` Now `rebuild_catalog`; the simulator reads `bot.content.catalog`
[2026-11-05 19:57:38] `icollect.bot.ui.pages.admin.operations` - Updated `OperationsPage` The second action button is Rebuild Catalog
[2026-11-05 19:57:38] `icollect.bot.cogs` - Updated `commands` The catalog, draw and profile cogs read `bot.content.catalog`
[2026-11-05 19:57:38] `tests.api.content` - Created `test_provider` Seven tests over publishing, the builder keywords and the sync config
[2026-11-05 19:57:39] `tests.startup` - Renamed `FakeCatalogBuilder` Now `FakeContentProvider`, with `ExplodingSyncProvider` and `ExplodingCatalogProvider`
[2026-11-05 19:57:39] `tests.bot.cogs` - Renamed `FakeCache` Now `FakeCatalog`, in the catalog and profile suites
[2026-11-05 19:57:39] `tests.fakes` - Updated `FakeAPI` Publishes its `cache` argument on a real `ContentProvider`
[2026-11-05 19:57:39] `icollect.api.content` - Updated `README.md` Records that `CatalogConfig` reaches the builder through the provider
[2026-11-05 19:57:40] `icollect.bot` - Updated `README.md` Documents `bot.content` and that the provider is the handle to hold
[2026-11-05 20:52:27] `icollect.api.analytics.service` - Renamed `GameAnalyticsService` Takes `catalog` rather than `cache`, held as `_catalog`
[2026-11-05 20:52:27] `icollect.api.analytics.simulator` - Renamed `DrawSimulator` Takes `catalog` rather than `cache`, held as `_catalog`
[2026-11-05 20:52:27] `icollect.api.collection.holdings` - Renamed `CollectionHoldings` build takes `catalog` rather than `cache`
[2026-11-05 20:52:28] `icollect.api.collection.service` - Renamed `CollectionService` Takes `catalog` rather than `cache`, held as `_catalog`
[2026-11-05 20:52:28] `icollect.api.dailies.service` - Renamed `DailyService` Takes `catalog` rather than `cache`, held as `_catalog`
[2026-11-05 20:52:28] `icollect.api.draw.rolling` - Renamed `DrawRoller` Takes `catalog` rather than `cache`, held as `_catalog`
[2026-11-05 20:52:29] `icollect.api.draw.service` - Renamed `DrawService` Takes `catalog` rather than `cache`, held as `_catalog`
[2026-11-05 20:52:29] `icollect.api.grading.service` - Renamed `GradingService` Takes `catalog` rather than `cache`, held as `_catalog`
[2026-11-05 20:52:29] `icollect.api.wishlist.service` - Renamed `WishlistService` Takes `catalog` rather than `cache`, held as `_catalog`
[2026-11-05 20:52:40] `icollect.api.core` - Updated `iCollectAPI` Six providers pass `catalog=` to the services they open
[2026-11-05 20:52:41] `icollect.pools.manager` - Renamed `PoolManager` build takes `catalog` rather than `cache`; every call site is positional
[2026-11-05 20:52:41] `icollect.api.catalog` - Updated `CatalogService` Docstrings name the catalog rather than the cache
[2026-11-05 20:52:41] `icollect.api.draw.errors` - Updated `DrawPoolInconsistencyError` Message and docstring name the catalog rather than the cache
[2026-11-05 20:52:42] `icollect.api.analytics.types` - Updated `ContentStats` Docstring names the in-memory catalog rather than the cache
[2026-11-05 20:52:42] `icollect.pools` - Updated `README.md` Names the catalog rather than the cache in the rebuild section
[2026-11-05 20:52:42] `tests.fakes` - Renamed `FakeAPI` Takes `catalog` rather than `cache`, still published on a real `ContentProvider`
[2026-11-05 20:52:42] `tests.startup` - Renamed `FakePoolManager` Holds `catalog` rather than `cache`, matching `PoolManager.build`
[2026-11-05 20:52:43] `tests.bot.cogs` - Renamed `FakeBot` The binder, dailies, draw, grading and wishlist doubles hold `catalog`
[2026-11-05 20:52:43] `tests` - Updated `prose` Thirty-one docstrings and comments name the catalog rather than the cache
[2026-11-05 21:09:15] `docs.branches.api-content` - Updated `carry-forward.md` Phase 5 landed, with open questions 16 to 18 and open question 7 answered
[2026-11-05 21:09:15] `docs.branches.api-content` - Updated `agent-reference.md` Phase 5 counts, the four traps and the corrected occurrence-count method
[2026-11-05 21:25:01] `docs.branches.api-content.prompts` - Created `content-phase-06.md` Phase 6 prompt, with the five \`cache\` groups in \`bot/\` measured by \`file:line\`
[2026-11-06 09:00:54] `icollect.bot.ui.views.catalog` - Updated `CatalogView` Takes `content: ContentProvider` in place of `cache: Catalog`, held as `_content`
[2026-11-06 09:00:54] `icollect.bot.ui.views.catalog` - Updated `CatalogView` Holds `_category`, `_series`, `_expansion` and `_card` as IDs, resolved per render in `_current_page`
[2026-11-06 09:00:54] `icollect.bot.ui.views.catalog` - Created `_rebuilt_without` An ID the live catalog no longer holds drops the hierarchy and renders `CatalogMenuPage`
[2026-11-06 09:00:55] `icollect.bot.cogs.catalog.commands` - Renamed `_cache` `_catalog`, with its ten readers; `_view` now passes `content = self._bot.content`
[2026-11-06 09:00:55] `icollect.bot.cogs.catalog.commands` - Renamed `cached` `chosen`, the `Category` that `/catalog series` resolved
[2026-11-06 09:00:55] `icollect.bot.cogs.draw.commands` - Renamed `_cache` `_catalog`, still with no readers
[2026-11-06 09:00:55] `icollect.bot.admin.types` - Renamed `cache_size_mb` `catalog_size_mb` on `BotStats`, with `cache_build_ms` to `catalog_build_ms`
[2026-11-06 09:00:56] `icollect.bot.ui.types.admin.section` - Updated `AdminSection` The `BOT` and `OPERATIONS` summaries name the catalog rather than a cache
[2026-11-06 09:00:56] `icollect.bot.ui.pages.catalog.card_catalog` - Renamed `cached_set` `set_`, in `CardCatalogEmbed` and `OptionsModal`
[2026-11-06 09:00:57] `icollect.bot` - Updated `README.md` Corrected the `BotClient` call, which named five parameters where there are three
[2026-11-06 09:00:57] `tests.bot.cogs.catalog` - Created `test_rebuild.py` Pins a `CatalogView` across a rebuild: the new catalog is resolved, a dropped series falls back to the menu
[2026-11-06 09:01:13] `icollect.bot.embeds.admin.bot_analytics` - Updated `_add_catalog` Field title is now `Catalog`, reading `catalog_size_mb` and `catalog_build_ms`
[2026-11-06 09:01:13] `icollect.bot` - Renamed `cache` Prose across fourteen modules in `ui/`, `embeds/` and `admin/` now names the catalog rather than a cache
[2026-11-06 12:05:46] `docs.branches.api-content.prompts` - Created `content-phase-07.md` Phase 7 prompt, with the 14 `CardRow` lines in `bot/` and the catalog suite premise it breaks
[2026-11-06 17:08:18] `icollect.api.catalog.service` - Updated `CatalogService` Takes `catalog: Catalog`, held as `_catalog`
[2026-11-06 17:08:18] `icollect.api.core` - Updated `catalog` Passes `content.catalog` to `CatalogService`
[2026-11-06 17:08:18] `icollect.api.catalog.service` - Updated `find_cards` Returns `tuple[tuple[Card, ...], int]`, dropped `load=["set"]`
[2026-11-06 17:08:18] `tests.api.catalog` - Updated `conftest` Added the `store` fixture, a `Catalog` over the suite rows
[2026-11-06 17:08:19] `tests.api.catalog` - Added `test_find` Catalog resolution, the dropped row and its WARNING
[2026-11-06 17:08:19] `icollect.bot.ui.views.catalog` - Updated `CatalogView` `_finder_rows` is `list[Card]`
[2026-11-06 17:08:19] `icollect.bot.ui.pages.catalog.card_finder` - Updated `CardFinderPage` Rows are `Card`; `_on_card_select` calls `go_card_info`
[2026-11-06 17:08:20] `icollect.bot.ui.pages.catalog.card_finder` - Updated `CardFinderEmbed` `card_list` and `_build_row` take `Card`
[2026-11-06 17:08:20] `icollect.bot.ui.selects.catalog` - Updated `ResultSelect` Now `RowSelect["Card"]`
[2026-11-06 17:08:20] `icollect.bot.ui.views.catalog` - Deleted `go_card_info_by_id` The finder hands over a `Card`, so there is no ID to resolve
[2026-11-06 17:42:39] `docs.branches.api-content.prompts` - Created `content-phase-final.md` The leftover phase: the `PrintRow` / `SetRow` collision, questions 9, 12, 15, 17, 18, 19 and 20
[2026-11-06 18:09:33] `icollect.pools.reports` - Renamed `PrintRateRow` Was `PrintRow`, which `icollect.database.models.print` also defines
[2026-11-06 18:09:33] `icollect.pools.reports` - Renamed `SetRateRow` Was `SetRow`, which `icollect.database.models.set` also defines
[2026-11-06 18:09:33] `tests.pools` - Updated `test_reports` Two row test IDs follow `PrintRateRow` and `SetRateRow`
[2026-11-06 18:09:34] `icollect.__main__` - Renamed `_build_catalog` Was `_build_cache`; the log on failure says catalog initialization
[2026-11-06 18:09:34] `icollect.__main__` - Renamed `_build_pools` First parameter `cache` is now `catalog`
[2026-11-06 18:09:34] `tests.startup` - Updated `test_pipeline` Three calls and one docstring follow `_build_catalog`
[2026-11-06 18:09:53] `icollect.pools.builder` - Updated `PoolBuilder` Docstring named the catalog a cache
[2026-11-06 18:09:53] `icollect.pools.pool` - Updated `PrintPool` Comment named `CatalogBuilder` the cache builder
[2026-11-06 18:09:54] `icollect.pools.config.filter` - Updated `is_empty` Docstring named the catalog models the cache layer
[2026-11-06 18:09:54] `icollect.api.content.catalog.models` - Fixed `cache_v2.builder` Cited by six graph comments; the module went when the catalog moved into the API
[2026-11-06 18:09:54] `icollect.bot` - Fixed `tests/unit` Six README and docstring paths under `bot/` named the retired test tree
[2026-11-06 18:09:55] `icollect.database` - Fixed `tests/unit` Two `README.md` paths named the retired test tree
[2026-11-06 18:09:55] `icollect.lib` - Fixed `tests/unit` One `README.md` path named the retired test tree
[2026-11-06 18:09:55] `icollect.pools` - Fixed `tests/unit` `README.md` named the retired test tree and claimed 217 tests, not 216
[2026-11-06 18:09:56] `config.logging` - Fixed `tests/unit` The comment on `modules` named the retired test tree
[2026-11-06 18:09:56] `tests` - Updated `README.md` Dropped the deleted `content/` entry and named `sync/` beside `catalog/`
[2026-11-06 20:38:56] `icollect.api.content.errors` - Created `ContentNotFoundError` Lookup branch under `iCollectException`, with `CategoryNotFoundError`, `SeriesNotFoundError`, `ExpansionNotFoundError` and `CardNotFoundError` moved in from `api.catalog`
[2026-11-06 20:38:57] `icollect.api.catalog` - Deleted `errors.py` The five classes joined `api.content.errors`; `CatalogError` had one subclass and no catch site
[2026-11-06 20:38:57] `icollect.api.catalog` - Updated `__init__.py` Exports `CatalogService` and `CardQuery` only, and no longer claims it reads `icollect.database` and nothing else
[2026-11-06 20:38:57] `icollect.bot.embeds.resolver` - Updated `resolve_error_embed` Matches `ContentNotFoundError` from `api.content`
[2026-11-06 20:38:58] `icollect.bot.cogs.catalog` - Updated `CatalogCommands` Raises the four not-found leaves from `api.content`
[2026-11-06 20:38:58] `tests.api.content` - Created `test_lookup_errors.py` Pins the lookup branch off `ValueError` and `ContentError`, and each leaf's `label` and `in_database`
[2026-11-06 20:42:58] `icollect.api.content` - Updated `README.md` The "One error tree" section is now two roots, with the `ContentNotFoundError` branch drawn and its sibling position explained
[2026-11-06 22:02:44] `icollect.api.content` - Created `query.py` Holds `CardQuery`, moved from `api.catalog.service`
[2026-11-06 22:02:44] `icollect.api.content` - Updated `__init__.py` Exports `CardQuery` under its own `# Query` group
[2026-11-06 22:02:44] `icollect.api.catalog` - Updated `service.py` Type-imports `CardQuery` from `api.content` rather than declaring it
[2026-11-06 22:02:45] `icollect.api.catalog` - Updated `__init__.py` Exports `CatalogService` alone
[2026-11-06 22:02:45] `icollect.bot.ui.modals` - Updated `RefineModal` Imports `CardQuery` from `api.content`
[2026-11-06 22:02:45] `icollect.bot.ui.pages.catalog` - Updated `card_finder` The page and its embed import `CardQuery` from `api.content`
[2026-11-06 22:02:45] `icollect.bot.ui.views` - Updated `CatalogView` Imports `CardQuery` from `api.content`, `CatalogService` from `api.catalog`
[2026-11-06 22:02:46] `icollect.bot.cogs.catalog` - Updated `CatalogCommands` Builds its `CardQuery` from the `api.content` import block
[2026-11-06 22:02:46] `tests.api.content` - Moved `test_query.py` From `tests/api/catalog/`, with `CardQuery` now imported from `api.content`
[2026-11-06 22:02:46] `tests.api.catalog` - Updated `test_find.py` Imports `CardQuery` from `api.content`
[2026-11-06 22:02:47] `icollect.api.content` - Updated `README.md` The shape block names `query.py`, and the one-direction rule says where a member that is neither direction sits
[2026-11-06 22:02:47] `tests` - Updated `README.md` The `api/catalog/` and `api/content/` rows follow the query tests
[2026-11-06 22:48:39] `icollect.api.content.catalog.store` - Updated `Catalog.find_cards` Added a `name` filter, resolved through `card_search` so the fold and the ranking are the index's
[2026-11-06 22:48:39] `icollect.api.content.query` - Updated `CardQuery.as_filters` Renders `Catalog.find_cards` keywords; `secret` is now `is_secret`
[2026-11-06 22:48:40] `icollect.api.catalog.service` - Updated `CatalogService.find_cards` Delegates to `Catalog.find_cards` and slices the page; `CardRepository` and `count_matching` are no longer reached
[2026-11-06 22:48:40] `icollect.api.catalog.service` - Fixed `find_cards` A page disagreed with its total, counting rows in the database but absent from the snapshot
[2026-11-06 22:48:40] `tests.api.content.catalog` - Added `test_queries` Four tests for the `name` filter: the fold, the ranking, the AND, and no match
[2026-11-06 22:48:41] `tests.api.catalog` - Updated `test_find` The two catalog-miss tests now assert one source for the page and the total
[2026-11-06 22:53:59] `tests.api.content.catalog` - Updated `test_queries` The ranking test builds its own store over an extra card, since the shared fixture sorts by ID in rank order and let a wrong filter pass
[2026-11-07 00:25:11] `icollect.api.content` - Created `live.py` Holds `publish_catalog` and `live_catalog` over one module-level catalog, joining the four configured singletons
[2026-11-07 00:25:11] `icollect.api.content` - Created `service.py` `ContentService` carries `catalog`, `publish`, `build` and `sync`; the session is optional and `config` is a required keyword
[2026-11-07 00:25:12] `icollect.api.content` - Deleted `provider.py` `ContentProvider` does not survive under a new name
[2026-11-07 00:25:12] `icollect.api.content` - Updated `__init__.py` Re-exports `ContentService` in place of `ContentProvider`; `live.py` is not re-exported
[2026-11-07 00:25:12] `icollect.api.core` - Updated `iCollectAPI` The `content` attribute is gone, replaced by a `content()` provider; the eight catalog reads go through `live_catalog()`
[2026-11-07 00:25:13] `icollect.api.core` - Updated `rebuild_catalog` Builds through `content()` and publishes through `publish_catalog()`
[2026-11-07 00:25:13] `icollect` - Updated `__main__` `_sync_content` and `_build_catalog` construct a `ContentService` against the session they open, and take `config` in place of the provider
[2026-11-07 00:25:13] `icollect.bot.client` - Updated `BotClient.content` Returns a sessionless `ContentService`; scaffolding for the readers that still take the snapshot off the client
[2026-11-07 00:25:13] `icollect.bot.admin.operations` - Updated `OperationsService.sync_content` Syncs inside `bot.api.content()` rather than a session of its own
[2026-11-07 00:25:14] `icollect.bot.ui.views.catalog` - Updated `CatalogView` `content` is annotated `ContentService`
[2026-11-07 00:25:26] `icollect.api.content` - Updated `README.md` `live.py` and `service.py` in the shape block, and a paragraph on where a member that reads and writes sits in the one-direction rule
[2026-11-07 00:25:26] `icollect.bot` - Updated `README.md` The API carries three handles, and `bot.content` forwards nothing
[2026-11-07 00:25:27] `tests` - Updated `conftest` `_reset_live_catalog`, the fifth autouse singleton reset
[2026-11-07 00:25:27] `tests.api.content` - Moved `test_service.py` Was `test_provider.py`; the 7 tests read the published catalog back off the service
[2026-11-07 00:25:27] `tests` - Updated `fakes` `FakeAPI` publishes the catalog it is handed, and only when it is handed one
[2026-11-07 00:25:27] `tests.startup` - Renamed `FakeContentService` Was `FakeContentProvider`; `ExplodingSyncService` and `ExplodingCatalogService` with it
[2026-11-07 00:25:28] `tests.startup` - Updated `test_pipeline` `_content` patches the service the two helpers construct, since each binds the session its helper opened
[2026-11-07 00:25:28] `tests.flows` - Updated `conftest` `Boot.content` is now `Boot.store`, a `Catalog`, and `env` publishes it per test
[2026-11-07 00:25:28] `tests.api` - Updated `test_core` The rebuild and publish tests assert through `live_catalog()`, and `_sync` runs inside `api.content()`
[2026-11-07 00:25:29] `tests` - Updated `README.md` test_core covers six singletons
[2026-11-07 10:34:11] `icollect.bot.client` - Deleted `content` Content is reached through `bot.api.content()`; the forwarding property is gone
[2026-11-07 10:34:12] `icollect.bot.ui.views.catalog` - Updated `CatalogView` `_load` resolves the held IDs per render and `_current_page` renders what it left
[2026-11-07 10:34:12] `icollect.bot.ui.views.catalog` - Updated `CatalogView` Takes `catalog`, a `ServiceFactory[ContentService]`, in place of a held service
[2026-11-07 10:34:12] `icollect.bot.ui.views.catalog` - Updated `_rebuilt_without` Reads the stored category list rather than taking a `Catalog`
[2026-11-07 10:34:12] `icollect.bot.ui.views.catalog` - Created `_resolve` `_find` beside it, splitting the two jobs `_load` now has
[2026-11-07 10:34:13] `icollect.bot.cogs.catalog.commands` - Deleted `_catalog` The ten readers open `bot.api.content()` where the read happens
[2026-11-07 10:34:13] `icollect.bot.cogs.draw.commands` - Deleted `_catalog` Had no caller; the comment above it now covers the pools alone
[2026-11-07 10:34:13] `icollect.bot.cogs.profile.commands` - Deleted `_catalog_cards` The count is read inside `_show`, which is the one consumer
[2026-11-07 10:34:14] `icollect.bot.admin.process_stats` - Updated `ProcessStats.bot_stats` A coroutine, opening `bot.api.content()`; `_catalog_counts` takes the catalog
[2026-11-07 10:34:14] `icollect.bot.ui.views.admin` - Updated `AdminView.simulate` Opens `bot.api.content()` for the simulator catalog
[2026-11-07 10:34:14] `icollect.bot.ui.views.admin` - Updated `_snapshot_bot` Awaits `bot_stats`, and no longer claims `ProcessStats` opens nothing
[2026-11-07 10:34:14] `icollect.bot` - Updated `README.md` Content has no forwarding property; every reader opens `bot.api.content()`
[2026-11-07 10:34:25] `tests.flows` - Created `test_catalog.py` Twelve tests driving every `/catalog` command and two autocompletes over the booted catalog
[2026-11-07 10:34:25] `tests.flows` - Updated `conftest` `FakeBot` carries the gateway and cog surface a page reads; `FlowIcons` and `FlowInteraction` beside it
[2026-11-07 10:34:25] `tests.flows` - Updated `run` Takes the command parameters a caller fills in
[2026-11-07 10:34:26] `tests.bot.cogs.catalog` - Updated `test_rebuild` `_load` is awaited before `_current_page`, the order `show_page` runs them in
[2026-11-07 10:34:26] `tests.bot.cogs.catalog` - Updated `test_random` `FakeBot` carries a `FakeAPI` rather than a service
[2026-11-07 10:34:26] `tests.bot.cogs.profile` - Updated `conftest` `_publish` replaces `_published`; `FakeBot` no longer carries a service
[2026-11-07 10:34:27] `tests.api` - Updated `test_core` Dropped the two `client.content` assertions and the client-publish test with the property
[2026-11-07 11:49:46] `icollect.api.content.service` - Updated `ContentService` Added `find_cards`, a plain method, and the awaited `require_category`, `require_series`, `require_expansion` and `require_card`
[2026-11-07 11:49:47] `icollect.api.content.service` - Created `_in_database` Asks one repository whether a row the catalog missed exists, answering False with no session and on any failure
[2026-11-07 11:49:47] `icollect.api.catalog` - Deleted `service.py` The three existence probes and the find became `ContentService` members
[2026-11-07 11:49:47] `icollect.api.catalog` - Deleted `__init__.py` The package exported `CatalogService` alone
[2026-11-07 11:49:48] `icollect.api.core` - Deleted `catalog` Nothing opens a `CatalogService`; no `api.catalog` property replaced it
[2026-11-07 11:49:48] `icollect.bot.cogs.catalog.commands` - Deleted `_exists` The string dispatch over three probes, now one `require_*` per lookup
[2026-11-07 11:49:48] `icollect.bot.cogs.catalog.commands` - Deleted `_service` The view takes one factory, so there is no second service to open
[2026-11-07 11:49:48] `icollect.bot.cogs.catalog.commands` - Updated `CatalogCommands` The five lookups each await one `require_*` inside the content block they already opened
[2026-11-07 11:49:49] `icollect.bot.ui.views.catalog` - Updated `CatalogView` Takes `catalog` alone; `_find` reads `find_cards` off the content service unawaited
[2026-11-07 11:49:49] `icollect.bot.ui.types.generics` - Updated `ServiceFactory` The docstring named `CatalogService` and four views that no longer spell the type privately
[2026-11-07 11:49:49] `icollect.bot.ui.pages.catalog.card_finder.embed` - Updated `CardFinderEmbed` The docstring said a find picks cards with a database query
[2026-11-07 11:49:50] `config.logging` - Renamed `api.catalog.service` Now `api.content.service`, the logger that replaced it
[2026-11-07 11:50:04] `tests.api.content` - Moved `test_find.py` From `tests/api/catalog/`; 21 tests call `find_cards` without awaiting it
[2026-11-07 11:50:04] `tests.api.content` - Moved `test_require.py` From `tests/api/catalog/test_existence.py`; the 8 probe tests assert the raised error and its `in_database`
[2026-11-07 11:50:05] `tests.api.content` - Created `conftest.py` The moved fixtures as `seeded`, `snapshot` and `content`; `catalog`, `store` and `service` all mean something else in this directory
[2026-11-07 11:50:05] `tests.api.content` - Added `test_require.py` Seven tests: the four resolved lookups, a category with no table, a sessionless service and a repository that raises
[2026-11-07 11:50:05] `tests.api.content` - Updated `test_query.py` Three references to the repository the find no longer reaches
[2026-11-07 11:50:05] `tests.api.catalog` - Deleted `__init__.py` The suite merged into `tests/api/content/`
[2026-11-07 11:50:06] `tests.flows` - Added `test_catalog.py` Five tests: the four not-found paths through the real cog, and a card synced after the build reporting a stale catalog
[2026-11-07 11:50:06] `tests.bot.cogs.catalog` - Updated `test_rebuild.py` The view takes two arguments
[2026-11-07 11:50:06] `tests` - Updated `test_api_is_client_free.py` Dropped `catalog` from `PROMOTED`, which names the whole service layer
[2026-11-07 11:50:06] `icollect.api.content` - Updated `README.md` The lookups and the find, the four leaves raised by the service rather than the cog, and the test counts
[2026-11-07 11:50:07] `tests` - Updated `README.md` The `api/catalog/` row deleted; the `content/` row names its five modules
[2026-11-08 00:00:00] `docs.branches.api-content-fixes` - Verified `carry-forward.md` Phase Final verification complete: all 4259 tests pass, single door access verified, removed symbols audited, and readiness confirmed for commit
[2026-11-08 14:12:57] `icollect.bot.ui.pages.catalog.card_finder.embed` - Updated `CardFinderEmbed` Removed the `Searching: the whole catalog` line, switched the `Matches` icon to `playing_cards`, and padded the name and set columns to the longest name on the page
[2026-11-08 14:13:08] `icollect.bot.ui.pages.catalog.card_finder.embed` - Updated `_build_filters` Series, expansion and set filters now display the actual name from the catalog rather than the raw id
[2026-11-08 14:13:19] `icollect.bot.ui.pages.catalog.card_finder.page` - Updated `CardFinderPage` Moved `ExitButton` to the left of `OptionsButton`
[2026-11-08 20:00:56] `icollect.bot.cogs.accounts` - Deleted `timezones` Registration no longer infers timezone from Discord locale
[2026-11-09 09:00:00] `icollect.bot.ui.modals.timezone` - Created `TimezoneModal` Modal allows IANA timezone selection with manual text entry
[2026-11-09 09:30:00] `icollect.lib.enums.setting` - Deleted `TimeZone` Removed the StrEnum timezone constraint, ZoneInfo now governs all timezone preferences
