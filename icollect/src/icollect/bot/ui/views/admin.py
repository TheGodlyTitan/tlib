from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from discord.abc import Messageable
from discord import HTTPException

from bot.features import (
    toggleable_extensions,
    set_extension_enabled,
)
from bot.embeds import (
    ActionResultEmbed,
    OperationResultEmbed,
)
from bot.admin import (
    OperationsService,
    ProcessStats,
)

from api.analytics import DrawSimulator
from api.moderation import ActionResult

from .base import PagedView
from ..modals import (
    PlayerIdModal,
    BalanceModal,
    DeleteModal,
    BanModal,
    XpModal,
)
from ..pages.admin import (
    AdminMenuPage,
    BotAnalyticsPage,
    GameAnalyticsPage,
    AnalyticsScopePage,
    ExtensionControlsPage,
    PlayerInspectorPage,
    OperationsPage,
    SimulatorPage,
)
from ..types import (
    AdminSection,
    AnalyticsScope,
    PlayerAction,
)

if TYPE_CHECKING:
    from discord import Interaction, Embed, File
    from ..modals import (
        SimulationRequest,
        BalanceChange,
        DeleteRequest,
    )
    from ..pages.base import Page
    from bot.client import BotClient
    from bot.admin import (
        AnalyticsSnapshot,
        OperationResult,
        BotStats,
    )
    from api.analytics import (
        SimulationResult,
        AccountStats,
    )
    from api.moderation import PlayerRecord


__all__ = (
    "AdminView",
)


LOG = logging.getLogger(__name__)


class AdminView(PagedView):
    """
    The whole admin panel: one message, one component tree, eight states.

    Holds the current section, the current analytics scope, and the data
    each panel needs as separate fields rather than a stack of pages.

    Navigation is two levels deep
    ----------------------------
    The control panel carries the section select and every other page
    carries Back, so `go_back` is the only transition a page asks for and
    it decides where back is: an analytics scope returns to the analytics
    hub, and everything else returns to the control panel. The section
    select used to sit on all seven pages, which made the same jump
    reachable two ways on every screen.

    Data is loaded when a panel is opened and again on Refresh, never on
    every render. A page rebuilt to reflect a toggled switch should not
    re-run the game aggregates to do it. A navigation that needs fresh
    figures says so by setting `_stale`, and `_load` is what reads it.

    Results clear themselves
    -----------------------
    Every action's result is sent beside the panel and deleted after
    `result_ttl` seconds. The panel is dense and an admin doing three
    things in a row was reading three stacked results, the oldest of which
    had stopped being true. The panel message itself is never swept.

    Services
    --------
    Each action opens its own session for the length of that action and
    closes it again, rather than one being held for the view's five-minute
    lifetime. `BotClient.get_service` commits on a clean exit and rolls
    back on any exception, so a half-applied moderation action is not
    reachable.

    Why the bot itself
    ------------------
    Unlike the catalog view, this one takes the bot rather than a handful
    of its parts: toggling an extension writes to `bot.app_config`, a
    catalog rebuild publishes through the API and replaces `bot.pools`,
    and the analytics read the gateway. Passing those separately would be
    passing most of the bot with extra steps.

    Ownership
    ---------
    Only the admin who ran `/admin` may use the components. The message is
    ephemeral, so in practice nobody else can see them. The check is there
    because "in practice" is not the standard a panel that can purge
    accounts should be held to.
    """

    def __init__(
        self,
        bot:        BotClient,
        admin_id:   int,
        *,
        window:     int   = 1000,
        result_ttl: float = 15.0,
        timeout:    float = 300.0,
    ) -> None:
        super().__init__(timeout=timeout)
        self._bot        = bot
        self._icons      = bot.icons
        self._admin_id   = admin_id
        self._window     = window
        self._result_ttl = result_ttl

        # ── Current Panel ─────────────────────────────────────────────────────

        self._section: AdminSection | None   = None
        self._scope:   AnalyticsScope | None = None

        # ── Panel Data ────────────────────────────────────────────────────────

        self._bot_stats:  BotStats | None          = None
        self._accounts:   AccountStats | None      = None
        self._analytics:  AnalyticsSnapshot | None = None
        self._record:     PlayerRecord | None      = None
        self._avatar_url: str | None               = None
        self._simulation: SimulationResult | None  = None

        # The ID the admin asked to inspect, which is what `_load`
        # reads. `_record` is what it loaded, and nothing clears it:
        # the section select always reopens the ID modal, so a record
        # left behind by an earlier inspection is unreachable.
        self._player_id: int | None = None

        self._stale = False

    # ── Guards ────────────────────────────────────────────────────────────────

    async def interaction_check(self, interaction: Interaction) -> bool:
        """
        Allow only the admin who opened the panel to drive it.

        Parameters
        ----------
        interaction : `Interaction`
            The component interaction to check.

        Returns
        -------
        `bool`
            True if this is the panel's owner.
        """
        if interaction.user.id == self._admin_id:
            return True

        LOG.warning(
            "User %s (%s) tried to drive an admin panel owned by %s.",
            interaction.user.name,
            interaction.user.id,
            self._admin_id,
        )
        await interaction.response.send_message(
            "This panel belongs to someone else.",
            ephemeral = True,
        )
        return False

    # ── Rendering ─────────────────────────────────────────────────────────────

    def _current_page(self) -> Page:
        """
        Resolve the page for the current section and scope.

        Returns
        -------
        `Page`
            The page to render. The control panel is the fallback, which
            is also what a player inspector with no record resolves to:
            the inspector is unreachable without one.
        """
        match self._section:
            case AdminSection.BOT:
                return BotAnalyticsPage(self, self._icons, self._bot_stats)
            case AdminSection.GAME:
                return self._analytics_page()
            case AdminSection.EXTENSIONS:
                return ExtensionControlsPage(
                    self,
                    self._icons,
                    toggleable_extensions(self._bot.app_config),
                )
            case AdminSection.PLAYER if self._record is not None:
                return PlayerInspectorPage(
                    self, self._icons, self._record, self._avatar_url,
                )
            case AdminSection.OPERATIONS:
                return OperationsPage(
                    self, self._icons, self._bot.pools.pool_ids,
                )
            case AdminSection.SIMULATOR:
                return SimulatorPage(
                    self,
                    self._icons,
                    self._bot.pools.pool_ids,
                    self._simulation,
                )
            case _:
                return AdminMenuPage(
                    self, self._icons, self._bot_stats, self._accounts,
                )

    def _analytics_page(self) -> Page:
        """The analytics hub, or one scope once one has been chosen."""
        if self._scope is None or self._analytics is None:
            return GameAnalyticsPage(self, self._icons)

        return AnalyticsScopePage(
            self, self._icons, self._scope, self._analytics,
        )

    # ── Navigation ────────────────────────────────────────────────────────────

    async def open(self, interaction: Interaction) -> None:
        """
        Send the panel for the first time, on the control panel.

        Parameters
        ----------
        interaction : `Interaction`
            The already-deferred command interaction.
        """
        self._stale = True
        await self.show_page(interaction)

    async def go_menu(self, interaction: Interaction) -> None:
        """Return to the control panel."""
        self._section = None
        self._scope   = None
        self._stale   = True
        await self.show_page(interaction)

    async def go_back(self, interaction: Interaction) -> None:
        """
        Leave the current page for whatever is above it.

        One step, not a history: an analytics scope goes up to the
        analytics hub and every other page goes up to the control panel.
        """
        if self._section is AdminSection.GAME and self._scope is not None:
            self._scope     = None
            self._analytics = None
            await self.show_page(interaction)
            return

        await self.go_menu(interaction)

    async def go_section(
        self,
        interaction: Interaction,
        section:     AdminSection,
    ) -> None:
        """
        Open one panel, loading whatever it needs.

        The player inspector is the exception: it opens an ID modal rather
        than a page, because the page has nothing to show until an ID has
        been given and a panel showing nobody with live moderation
        controls on it is how the wrong account gets banned.

        Parameters
        ----------
        interaction : `Interaction`
            The select interaction.
        section : `AdminSection`
            The panel to open.
        """
        if section is AdminSection.PLAYER:
            await interaction.response.send_modal(
                PlayerIdModal(on_submit=self.inspect_player_id),
            )
            return

        self._log(interaction, f"opened {section.label}")
        self._section = section
        self._scope   = None
        self._stale   = True
        await self.show_page(interaction)

    async def go_scope(
        self,
        interaction: Interaction,
        scope:       AnalyticsScope,
    ) -> None:
        """
        Open one analytics scope from the hub.

        Parameters
        ----------
        interaction : `Interaction`
            The select interaction.
        scope : `AnalyticsScope`
            The scope to open.
        """
        self._log(interaction, f"opened {scope.label}")
        self._section = AdminSection.GAME
        self._scope   = scope
        self._stale   = True
        await self.show_page(interaction)

    async def refresh(self, interaction: Interaction) -> None:
        """Re-read the current panel's data and render it again."""
        self._stale = True
        await self.show_page(interaction)

    async def _load(self) -> None:
        """
        Load the data the current panel reads, if a navigation asked.

        Runs on every render, so the flag is the whole of the decision:
        a panel rebuilt to show a toggled switch must not re-run the
        game aggregates to do it.
        """
        if not self._stale:
            return

        self._stale = False

        match self._section:
            case None:
                await self._load_menu()
            case AdminSection.BOT:
                self._bot_stats = await self._snapshot_bot()
            case AdminSection.GAME if self._scope is not None:
                self._analytics = await self._snapshot_scope(self._scope)
            case AdminSection.PLAYER if self._player_id is not None:
                await self._load_record(self._player_id)
            case _:
                # The analytics hub, extensions, operations and the
                # simulator read live state at render time, or nothing at
                # all. There is nothing to fetch.
                pass

    async def _load_menu(self) -> None:
        """Snapshot the process, and the account count beside it."""
        self._bot_stats = await self._snapshot_bot()
        self._accounts  = await self._snapshot_accounts()

    # ── Extension Controls ────────────────────────────────────────────────────

    async def toggle_extension(
        self,
        interaction: Interaction,
        name:        str,
    ) -> None:
        """
        Flip one extension's switch and re-render the panel.

        Parameters
        ----------
        interaction : `Interaction`
            The select interaction.
        name : `str`
            The extension to toggle.
        """
        states = toggleable_extensions(self._bot.app_config)

        if name not in states:
            await self._report(
                interaction,
                self._failed(f"`{name}` has no enabled switch."),
            )
            return

        target = not states[name]
        set_extension_enabled(self._bot.app_config, name, target)
        self._log(
            interaction,
            f"{'enabled' if target else 'disabled'} extension {name!r}",
            level = logging.WARNING,
        )

        await self.show_page(interaction)
        await self._followup(
            interaction,
            self._action_embed(
                self._ok(
                    f"`{name}` is now "
                    f"**{'enabled' if target else 'disabled'}**.",
                    "In memory only. A restart returns to the config file.",
                ),
            ),
        )

    async def reload_extension(
        self,
        interaction: Interaction,
        name:        str,
    ) -> None:
        """
        Re-import one extension's modules, rolling back on failure.

        Parameters
        ----------
        interaction : `Interaction`
            The select interaction.
        name : `str`
            The extension to reload.
        """
        await self._operate(
            interaction,
            lambda service: service.reload_extension(name),
        )

    # ── Player Inspector ──────────────────────────────────────────────────────

    async def inspect_player_id(
        self,
        interaction: Interaction,
        player_id:   int | None,
    ) -> None:
        """
        Open the inspector on a hand-entered ID.

        The only way into the inspector, used both by the section select
        and by the Search button on an open inspection.

        Parameters
        ----------
        interaction : `Interaction`
            The modal submit interaction.
        player_id : `int` | `None`
            The parsed ID, or None if the entry was not a number.
        """
        if player_id is None:
            await self._report(
                interaction,
                self._failed("That is not a Discord ID: digits only."),
            )
            return

        self._log(interaction, f"inspected player {player_id}")
        self._section   = AdminSection.PLAYER
        self._scope     = None
        self._player_id = player_id
        self._stale     = True
        await self.show_page(interaction)

    async def run_action(
        self,
        interaction: Interaction,
        action:      PlayerAction,
    ) -> None:
        """
        Carry out one action from the inspector's select.

        Four of the seven open a modal first, because they need a value or
        a confirmation. The other three are complete as chosen and run
        against the loaded record.

        Parameters
        ----------
        interaction : `Interaction`
            The select interaction.
        action : `PlayerAction`
            The action chosen.
        """
        if self._record is None:
            await self._report(
                interaction,
                self._failed("No player is loaded."),
            )
            return

        match action:
            case PlayerAction.BAN:
                modal = BanModal(on_submit=self.ban_player)
            case PlayerAction.DELETE:
                modal = DeleteModal(on_submit=self.delete_player)
            case PlayerAction.BALANCE:
                modal = BalanceModal(
                    icons     = self._icons,
                    on_submit = self.adjust_balance,
                )
            case PlayerAction.XP:
                modal = XpModal(on_submit=self.set_xp)
            case PlayerAction.UNBAN:
                await self.unban_player(interaction)
                return
            case PlayerAction.RESTORE:
                await self.restore_player(interaction)
                return
            case PlayerAction.PITY:
                await self.reset_pity(interaction)
                return

        await interaction.response.send_modal(modal)

    async def ban_player(self, interaction: Interaction, reason: str) -> None:
        """Ban the loaded player, or revise their existing ban's reason."""
        await self._act(
            interaction,
            lambda service, target: service.ban(
                target, reason=reason, by=interaction.user.id,
            ),
        )

    async def unban_player(self, interaction: Interaction) -> None:
        """Lift the loaded player's ban."""
        await self._act(
            interaction,
            lambda service, target: service.unban(
                target, by=interaction.user.id,
            ),
        )

    async def delete_player(
        self,
        interaction: Interaction,
        permanent:   DeleteRequest,
    ) -> None:
        """
        Delete the loaded player's account, soft or permanently.

        Refuses an unconfirmed submission without touching anything. A
        modal cannot reject a field and reopen itself, so the refusal is
        reported and the admin reopens it.

        Parameters
        ----------
        interaction : `Interaction`
            The modal submit interaction.
        permanent : `DeleteRequest`
            True to purge, False to soft-delete, None if the confirmation
            did not match.
        """
        if permanent is None:
            await self._report(
                interaction,
                self._failed(
                    "Deletion cancelled.",
                    "The confirmation field did not match, so nothing was "
                    "deleted.",
                ),
                target = self._record.player_id if self._record else None,
            )
            return

        if permanent:
            await self._act(
                interaction,
                lambda service, target: service.purge(
                    target, by=interaction.user.id,
                ),
            )
            return

        await self._act(
            interaction,
            lambda service, target: service.delete(
                target, by=interaction.user.id,
            ),
        )

    async def restore_player(self, interaction: Interaction) -> None:
        """Restore the loaded player's soft-deleted account."""
        await self._act(
            interaction,
            lambda service, target: service.restore(
                target, by=interaction.user.id,
            ),
        )

    async def adjust_balance(
        self,
        interaction: Interaction,
        change:      BalanceChange,
    ) -> None:
        """
        Credit or debit the loaded player's balance.

        Parameters
        ----------
        interaction : `Interaction`
            The modal submit interaction.
        change : `BalanceChange`
            The currency and signed amount, or None if unparseable.
        """
        if change is None:
            await self._report(
                interaction,
                self._failed("That amount is not a whole number."),
            )
            return

        currency, amount = change
        await self._act(
            interaction,
            lambda service, target: service.adjust_balance(
                target,
                currency = currency,
                amount   = amount,
                by       = interaction.user.id,
            ),
        )

    async def set_xp(
        self,
        interaction: Interaction,
        amount:      int | None,
    ) -> None:
        """
        Set the loaded player's total XP.

        Parameters
        ----------
        interaction : `Interaction`
            The modal submit interaction.
        amount : `int` | `None`
            The exact total, or None if the entry was not a number.
        """
        if amount is None:
            await self._report(
                interaction,
                self._failed("XP must be a whole, non-negative number."),
            )
            return

        await self._act(
            interaction,
            lambda service, target: service.set_xp(
                target, amount=amount, by=interaction.user.id,
            ),
        )

    async def reset_pity(self, interaction: Interaction) -> None:
        """Reset the loaded player's pity streak."""
        await self._act(
            interaction,
            lambda service, target: service.reset_pity(
                target, by=interaction.user.id,
            ),
        )

    async def _act(self, interaction: Interaction, action) -> None:
        """
        Run one moderation action, then re-read and re-render the record.

        Re-reading is the point: an action changes exactly the fields the
        inspector is showing, and leaving the old record on screen would
        make a successful ban look like it did nothing.

        Parameters
        ----------
        interaction : `Interaction`
            The interaction that triggered the action.
        action : `Callable`
            Given the service and the target ID, returns the awaitable
            that performs the action.
        """
        if self._record is None:
            await self._report(
                interaction,
                self._failed("No player is loaded."),
            )
            return

        target = self._record.player_id
        await self._defer(interaction)

        async with self._bot.api.moderation() as service:
            result = await action(service, target)

        self._stale = True
        await self.show_page(interaction)
        await self._followup(
            interaction,
            self._action_embed(result, target),
        )

    # ── Operations ────────────────────────────────────────────────────────────

    async def sync_content(self, interaction: Interaction) -> None:
        """Re-run the YAML content sync into the database."""
        await self._operate(
            interaction, lambda service: service.sync_content(),
        )

    async def rebuild_catalog(self, interaction: Interaction) -> None:
        """Rebuild the catalog, and the pools from it."""
        await self._operate(
            interaction, lambda service: service.rebuild_catalog(),
        )

    async def rebuild_pools(self, interaction: Interaction) -> None:
        """Rebuild every pool against the catalog in memory."""
        await self._operate(
            interaction, lambda service: service.rebuild_pools(),
        )

    async def rebuild_icons(self, interaction: Interaction) -> None:
        """Reload every icon, free-text and enum-backed alike."""
        await self._operate(
            interaction, lambda service: service.rebuild_icons(),
        )

    async def report_pool(
        self,
        interaction: Interaction,
        pool_id:     str,
    ) -> None:
        """
        Render one pool's tables and send them to the admin who asked.

        Parameters
        ----------
        interaction : `Interaction`
            The select interaction.
        pool_id : `str`
            The pool to report on.
        """
        await self._operate(
            interaction,
            lambda service: service.pool_report(pool_id),
            dm = True,
        )

    async def _operate(
        self,
        interaction: Interaction,
        task,
        *,
        dm:          bool = False,
    ) -> None:
        """
        Run one operational task and report what it did.

        Parameters
        ----------
        interaction : `Interaction`
            The interaction that triggered the task.
        task : `Callable`
            Given the service, returns the awaitable that runs the task.
        dm : `bool`
            Whether to send the result to the admin directly rather than
            as an ephemeral reply. For a task whose output is attachments
            worth keeping — the panel deletes its own results after
            `result_ttl`, and that takes their files with it.
        """
        await self._defer(interaction)

        # Not through `get_service`: nothing in `OperationsService`
        # touches a table any more, so there is no transaction to open.
        service = OperationsService(self._bot)
        result: OperationResult = await task(service)

        self._log(
            interaction,
            f"ran operation {result.title!r}: "
            f"{'ok' if result.ok else 'failed'}",
            level = logging.WARNING,
        )

        await self.show_page(interaction)

        if dm:
            await self._deliver(interaction, result)
            return

        await self._followup(
            interaction,
            OperationResultEmbed(self._icons, result),
            files = result.files,
        )

    async def _deliver(
        self,
        interaction: Interaction,
        result:      OperationResult,
    ) -> None:
        """
        Send a result to the admin's DMs, falling back to the channel the
        panel was opened in.

        DMs first, because the attachments are the point and an ephemeral
        reply takes its files with it when it expires. Closed DMs are the
        ordinary case for an admin who has never messaged the bot, so the
        channel is a fallback rather than a refusal — and either way the
        panel says where it landed, since a DM arrives somewhere the
        admin is not currently looking.

        Each attempt re-seeks the attachments: a send that fails on the
        response has already read them, so a retry would upload nothing.

        Parameters
        ----------
        interaction : `Interaction`
            The interaction that triggered the task.
        result : `OperationResult`
            What to send.
        """
        embed   = OperationResultEmbed(self._icons, result)
        channel = interaction.channel

        targets: list[tuple[Messageable, str]] = [
            (interaction.user, "Report sent to your DMs."),
        ]
        if isinstance(channel, Messageable):
            targets.append((channel, "Report posted in this channel."))

        for target, summary in targets:
            for file in result.files:
                file.reset(seek=True)
            try:
                await target.send(embed=embed, files=result.files)
            except HTTPException:
                continue
            await self._followup(
                interaction, self._action_embed(self._ok(summary)),
            )
            return

        await self._followup(
            interaction,
            self._action_embed(self._failed(
                "Could not deliver the report.",
                "Your DMs are closed and it could not be posted here "
                "either.",
            )),
        )

    # ── Simulator ─────────────────────────────────────────────────────────────

    async def simulate(
        self,
        interaction: Interaction,
        request:     SimulationRequest,
    ) -> None:
        """
        Roll a pool and show the distribution.

        Parameters
        ----------
        interaction : `Interaction`
            The modal submit interaction.
        request : `SimulationRequest`
            The pool and roll count, or None if either was unusable.
        """
        if request is None:
            await self._report(
                interaction,
                self._failed("Pick a pool and give a whole number of rolls."),
            )
            return

        pool_id, rolls = request
        self._section = AdminSection.SIMULATOR

        await self._defer(interaction)

        async with self._bot.api.content() as content:
            catalog = content.catalog

        simulator = DrawSimulator(catalog, self._bot.pools)
        self._simulation = simulator.simulate(pool_id, rolls=rolls)

        self._log(interaction, f"simulated {rolls} roll(s) against {pool_id!r}")
        await self.show_page(interaction)

    # ── Data Loading ──────────────────────────────────────────────────────────

    async def _snapshot_bot(self) -> BotStats:
        """
        Read the process snapshot.

        These figures come off the running client and the two
        projections, so the service `ProcessStats` opens for the catalog
        issues no statement and takes no connection.
        """
        return await ProcessStats(self._bot).bot_stats()

    async def _snapshot_accounts(self) -> AccountStats | None:
        """
        Count the accounts the control panel reports.

        Returns None on any failure rather than raising. This is the one
        database read the root panel makes, and a database outage is
        exactly when an admin needs the panel that reports uptime and pool
        health to still open.
        """
        try:
            async with self._analytics_service() as service:
                return await service.account_stats()
        except Exception:
            LOG.exception("Account count for the control panel failed.")
            return None

    def _analytics_service(self):
        """
        Open a `GameAnalyticsService` over a fresh session.

        Not `_analytics`: that name holds the loaded snapshot, and
        an instance attribute shadows a method of the same name, so
        every call through here resolved to `None()`.

        The provider reads the two projections off the API at the
        point of use rather than capturing them, because an admin
        rebuild replaces both while this view is still open.
        """
        return self._bot.api.analytics(window=self._window)

    async def _snapshot_scope(
        self,
        scope: AnalyticsScope,
    ) -> AnalyticsSnapshot:
        """
        Run the aggregate one analytics scope needs, and only that one.

        Parameters
        ----------
        scope : `AnalyticsScope`
            The scope being opened.

        Returns
        -------
        `AnalyticsSnapshot`
            The snapshot its embed renders from.
        """
        if scope is AnalyticsScope.COMMANDS:
            return ProcessStats(self._bot).command_stats()

        async with self._analytics_service() as service:
            match scope:
                case AnalyticsScope.DATABASE:
                    return await service.database_stats()
                case AnalyticsScope.ACCOUNTS:
                    return await service.account_stats()
                case AnalyticsScope.ECONOMY:
                    return await service.economy_stats()
                case AnalyticsScope.CONTENT:
                    return await service.content_stats()
                case _:
                    return await service.draw_stats()

    async def _load_record(self, player_id: int) -> None:
        """Re-read one player's record, and the avatar shown beside it."""
        async with self._bot.api.moderation() as service:
            self._record = await service.lookup(player_id)

        self._avatar_url = await self._avatar(player_id)

    async def _avatar(self, player_id: int) -> str | None:
        """
        Resolve a player's avatar for the inspector's thumbnail.

        Falls back to an API fetch when the user is not cached, which is
        the common case here: the IDs an admin looks up are often ones who
        have left every guild the bot is in. A failed fetch renders no
        thumbnail rather than failing the page.
        """
        user = self._bot.get_user(player_id)

        if user is None:
            try:
                user = await self._bot.fetch_user(player_id)
            except HTTPException:
                LOG.debug("No Discord user resolves for %s.", player_id)
                return None

        return user.display_avatar.url

    # ── Responding ────────────────────────────────────────────────────────────

    async def _followup(
        self,
        interaction: Interaction,
        embed:       Embed,
        *,
        files:       list[File] | None = None,
    ) -> None:
        """
        Send a result alongside the panel, and schedule its deletion.

        `wait=True` is what makes the message available to delete. The
        deletion runs in the background and swallows its own failures, so
        a result nobody deleted is never an error on the next action.
        """
        message = await interaction.followup.send(
            embed     = embed,
            files     = files or [],
            ephemeral = True,
            wait      = True,
        )
        await message.delete(delay=self._result_ttl)

    async def _report(
        self,
        interaction: Interaction,
        result:      ActionResult,
        *,
        target:      int | None = None,
    ) -> None:
        """
        Answer a refusal that changed nothing.

        No re-render: nothing happened, so the panel on screen is still
        correct and editing it would only make the message flicker.

        Parameters
        ----------
        interaction : `Interaction`
            The interaction to answer.
        result : `ActionResult`
            The refusal to report.
        target : `int` | `None`
            The player it concerned, where it concerned one. Omitted for
            a refusal about the panel rather than about a player.
        """
        embed = self._action_embed(result, target)

        if interaction.response.is_done():
            await self._followup(interaction, embed)
            return

        await interaction.response.send_message(
            embed        = embed,
            ephemeral    = True,
            delete_after = self._result_ttl,
        )

    def _action_embed(
        self,
        result: ActionResult,
        target: int | None = None,
    ) -> Embed:
        """Render one action's outcome."""
        return ActionResultEmbed(self._icons, result, target)

    @staticmethod
    def _ok(summary: str, detail: str | None = None) -> ActionResult:
        """An action that took effect."""
        return ActionResult(True, summary, detail)

    @staticmethod
    def _failed(summary: str, detail: str | None = None) -> ActionResult:
        """An action that did not."""
        return ActionResult(False, summary, detail)

    # ── Internals ─────────────────────────────────────────────────────────────

    def _log(
        self,
        interaction: Interaction,
        what:        str,
        *,
        level:       int = logging.DEBUG,
    ) -> None:
        """Record what an admin did, at a level matching how much it matters."""
        LOG.log(
            level,
            "Admin %s (%s) %s.",
            interaction.user.name,
            interaction.user.id,
            what,
        )
