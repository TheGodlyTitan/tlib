from __future__ import annotations
import asyncio

import pytest

from scrydex.errors import LocalOnlyError, PlanAccessError, UnknownPlanError
from scrydex.account import AccountNamespace, Feature, Plan, PlanAccess

from support.payloads import payload
from support.scripted import answer, api_client, offline_client


USAGE = payload("usage")


def usage(**changes: object):
    return answer(body={"data": {**USAGE, **changes}})


async def test_usage_names_the_plan():
    client, transport = api_client(usage())
    account = AccountNamespace(client)

    assert (await account.get_usage()).monthly_credits == 5_000
    assert await account.resolve_plan() is Plan.STARTER
    assert len(transport.calls) == 2


async def test_a_local_client_has_no_account():
    with pytest.raises(LocalOnlyError):
        await AccountNamespace(offline_client()).get_usage()


async def test_the_plan_is_read_once_by_callers_at_the_same_time():
    client, transport = api_client(usage())
    access = PlanAccess(AccountNamespace(client), None)

    assert await asyncio.gather(access.read(), access.read()) == [
        Plan.STARTER, Plan.STARTER,
    ]
    assert len(transport.calls) == 1


async def test_a_feature_outside_the_plan_is_refused():
    client, transport = api_client(usage())
    access = PlanAccess(AccountNamespace(client), Plan.STARTER)

    await access.require()
    await access.require(Feature.RAW_PRICES)
    with pytest.raises(PlanAccessError) as caught:
        await access.require(Feature.RAW_PRICES, Feature.POP_REPORTS)
    assert caught.value.features == ("pop_reports",)
    assert transport.calls == []


async def test_an_unknown_allowance_is_not_guessed():
    client, _ = api_client(usage(credits_remaining=7_492))
    with pytest.raises(UnknownPlanError) as caught:
        await PlanAccess(AccountNamespace(client), None).read()
    assert caught.value.monthly_credits == 7_500
