from datetime import date, timedelta

import pytest
from httpx import AsyncClient
from pydantic import ValidationError
from test_api import register

from campusflow_agent.accounts import AccountStore
from campusflow_agent.recall import INTERVALS, RecallPatch, RecallStore, RecallWrite, next_schedule
from campusflow_agent.toolkit import ToolkitError

TODAY = date(2026, 11, 18)


def user(accounts, name="first"):
    return accounts.register(email=f"{name}@example.invalid", password="synthetic-only",
                             display_name="合成", api_key_encrypted="", api_key_hint="").user_id


def test_schedule_expands_on_recall_and_resets_on_lapse():
    assert next_schedule(0, "good", TODAY) == (1, TODAY + timedelta(days=2))
    assert next_schedule(1, "easy", TODAY) == (3, TODAY + timedelta(days=7))
    assert next_schedule(3, "hard", TODAY) == (3, TODAY + timedelta(days=7))
    assert next_schedule(5, "again", TODAY) == (0, TODAY + timedelta(days=1))
    last = len(INTERVALS) - 1
    assert next_schedule(last, "easy", TODAY) == (last, TODAY + timedelta(days=INTERVALS[last]))


def test_cards_first_come_back_tomorrow_and_reviews_are_single_use_per_due_day():
    accounts = AccountStore(":memory:")
    owner, other = user(accounts), user(accounts, "second")
    recall = RecallStore(accounts)
    draft = RecallWrite(course="数据结构", prompt="  红黑树插入后最多旋转几次？ ", answer="2 次")
    card = recall.create(owner, draft, TODAY)
    assert card.prompt == "红黑树插入后最多旋转几次？"
    assert card.due_on == TODAY + timedelta(days=1) and card.due_in_days == 1
    assert recall.deck(owner, TODAY).due_count == 0

    tomorrow = TODAY + timedelta(days=1)
    deck = recall.deck(owner, tomorrow)
    assert [item.card_id for item in deck.due] == [card.card_id]
    reviewed = recall.review(owner, card.card_id, "good", tomorrow)
    assert (reviewed.stage, reviewed.due_in_days, reviewed.reviews) == (1, 2, 1)
    with pytest.raises(ToolkitError) as repeated:
        recall.review(owner, card.card_id, "good", tomorrow)
    assert repeated.value.code == "RECALL_NOT_DUE"
    after = recall.deck(owner, tomorrow)
    assert (after.due_count, after.reviewed_today) == (0, 1)

    forgot = recall.review(owner, card.card_id, "again", tomorrow + timedelta(days=2))
    assert (forgot.stage, forgot.lapses, forgot.due_in_days) == (0, 1, 1)

    with pytest.raises(ToolkitError) as hidden:
        recall.review(other, card.card_id, "good", tomorrow + timedelta(days=9))
    assert hidden.value.status_code == 404
    assert recall.deck(other, TODAY).total == 0


def test_mastery_edit_delete_and_assistant_context():
    accounts = AccountStore(":memory:")
    owner = user(accounts)
    recall = RecallStore(accounts)
    card = recall.create(owner, RecallWrite(course="高数", prompt="洛必达法则适用条件"), TODAY)
    day = TODAY + timedelta(days=1)
    for _ in range(2):
        card = recall.review(owner, card.card_id, "easy", day)
        day = card.due_on
    assert card.stage == 4 and recall.deck(owner, day).mastered == 1
    assert recall.prompt_context(owner, TODAY) == ""
    assert "1 张课后回忆卡" in recall.prompt_context(owner, day)
    assert "高数" in recall.prompt_context(owner, day)
    edited = recall.update(owner, card.card_id, RecallPatch(answer="0/0 或 ∞/∞ 型"))
    assert edited.answer == "0/0 或 ∞/∞ 型" and edited.prompt == "洛必达法则适用条件"
    recall.delete(owner, card.card_id)
    assert recall.deck(owner, day).total == 0
    with pytest.raises(ValidationError):
        RecallWrite(prompt="   ")
    with pytest.raises(ValidationError):
        RecallWrite(prompt="x", grade="good")


@pytest.mark.asyncio
async def test_recall_routes_require_login_and_round_trip(client: AsyncClient) -> None:
    assert (await client.get("/api/v1/recall")).status_code == 401
    await register(client)
    created = await client.post("/api/v1/recall/cards",
                                json={"course": "操作系统", "prompt": "什么是页表？"})
    assert created.status_code == 201
    card = created.json()
    assert card["stage"] == 0 and card["due_in_days"] == 1
    deck = (await client.get("/api/v1/recall")).json()
    assert deck["total"] == 1 and deck["due"] == []
    path = f"/api/v1/recall/cards/{card['card_id']}"
    early = await client.post(f"{path}/reviews", json={"grade": "good"})
    assert early.status_code == 409 and early.json()["code"] == "RECALL_NOT_DUE"
    invalid = await client.post(f"{path}/reviews", json={"grade": "perfect"})
    assert invalid.status_code == 422
    patched = await client.patch(path, json={"answer": "虚拟页到物理页的映射"})
    assert patched.json()["answer"] == "虚拟页到物理页的映射"
    assert (await client.delete(path)).status_code == 204
    assert (await client.delete(path)).status_code == 404
