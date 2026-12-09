"""After-class recall cards: one question per lecture, reviewed on a spaced schedule.

A student writes a short question (and optionally the answer) right after a class, tagged
with that course. Each card comes back on an expanding schedule (1, 2, 4, 7, 15, 30, 60
days); remembering it pushes it further out and forgetting brings it back tomorrow. Cards
are entered by the account owner only and are never written by the Agent.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Literal
from uuid import uuid4

from fastapi import Depends, Response, status
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .accounts import AccountStore, UserRecord
from .toolkit import ToolkitError, _clean, _now, shanghai_today

INTERVALS = (1, 2, 4, 7, 15, 30, 60)
MASTERED_STAGE = 4  # a 15-day interval or longer
MAX_CARDS = 500

RecallGrade = Literal["again", "hard", "good", "easy"]


class RecallWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")
    course: str = Field(default="", max_length=40)
    prompt: str = Field(min_length=1, max_length=200)
    answer: str = Field(default="", max_length=500)

    @field_validator("prompt")
    @classmethod
    def clean_prompt(cls, value: str) -> str:
        return _clean(value)

    @field_validator("course", "answer")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()


class RecallPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    course: str | None = Field(default=None, max_length=40)
    prompt: str | None = Field(default=None, min_length=1, max_length=200)
    answer: str | None = Field(default=None, max_length=500)

    @field_validator("prompt")
    @classmethod
    def clean_prompt(cls, value: str | None) -> str | None:
        return None if value is None else _clean(value)

    @field_validator("course", "answer")
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        return None if value is None else value.strip()


class ReviewWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")
    grade: RecallGrade


class RecallCard(BaseModel):
    card_id: str
    course: str
    prompt: str
    answer: str
    stage: int
    due_on: date
    due_in_days: int
    reviews: int
    lapses: int
    last_reviewed_on: date | None
    created_at: str


class RecallDeck(BaseModel):
    today: date
    due: list[RecallCard] = Field(description="Cards due today or overdue, oldest due first.")
    cards: list[RecallCard] = Field(description="Every card, soonest due first.")
    total: int
    due_count: int
    reviewed_today: int
    mastered: int


def next_schedule(stage: int, grade: RecallGrade, today: date) -> tuple[int, date]:
    """Return (new stage, next due day) for a review given on ``today``."""
    last = len(INTERVALS) - 1
    if grade == "again":
        return 0, today + timedelta(days=1)
    if grade == "hard":
        stage = max(0, min(stage, last))
    elif grade == "good":
        stage = min(stage + 1, last)
    else:
        stage = min(stage + 2, last)
    return stage, today + timedelta(days=INTERVALS[stage])


class RecallStore:
    def __init__(self, accounts: AccountStore) -> None:
        self.accounts = accounts
        with accounts._lock, accounts._connection:
            accounts._connection.executescript("""
                CREATE TABLE IF NOT EXISTS toolkit_recall_cards (
                    card_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                    course TEXT NOT NULL DEFAULT '',
                    prompt TEXT NOT NULL,
                    answer TEXT NOT NULL DEFAULT '',
                    stage INTEGER NOT NULL DEFAULT 0,
                    due_on TEXT NOT NULL,
                    reviews INTEGER NOT NULL DEFAULT 0,
                    lapses INTEGER NOT NULL DEFAULT 0,
                    last_reviewed_on TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS toolkit_recall_user_due
                    ON toolkit_recall_cards(user_id, due_on);
            """)

    @property
    def _db(self):
        return self.accounts._connection

    @staticmethod
    def _card(row, today: date) -> RecallCard:
        due = date.fromisoformat(row["due_on"])
        last = row["last_reviewed_on"]
        return RecallCard(
            card_id=row["card_id"], course=row["course"], prompt=row["prompt"],
            answer=row["answer"],
            stage=row["stage"], due_on=due, due_in_days=(due - today).days, reviews=row["reviews"],
            lapses=row["lapses"], last_reviewed_on=date.fromisoformat(last) if last else None,
            created_at=row["created_at"],
        )

    def _owned(self, card_id: str, user_id: str):
        row = self._db.execute(
            "SELECT * FROM toolkit_recall_cards WHERE card_id = ? AND user_id = ?",
            (card_id, user_id),
        ).fetchone()
        if row is None:
            raise ToolkitError(404, "NOT_FOUND", "记录不存在或已删除。")
        return row

    def deck(self, user_id: str, today: date | None = None) -> RecallDeck:
        today = today or shanghai_today()
        with self.accounts._lock:
            rows = self._db.execute(
                "SELECT * FROM toolkit_recall_cards WHERE user_id = ? ORDER BY due_on, created_at",
                (user_id,),
            ).fetchall()
        cards = [self._card(row, today) for row in rows]
        due = [card for card in cards if card.due_on <= today]
        return RecallDeck(
            today=today, due=due, cards=cards, total=len(cards), due_count=len(due),
            reviewed_today=sum(1 for card in cards if card.last_reviewed_on == today),
            mastered=sum(1 for card in cards if card.stage >= MASTERED_STAGE),
        )

    def create(self, user_id: str, payload: RecallWrite, today: date | None = None) -> RecallCard:
        today = today or shanghai_today()
        with self.accounts._lock, self._db:
            count = self._db.execute(
                "SELECT COUNT(*) FROM toolkit_recall_cards WHERE user_id = ?", (user_id,)
            ).fetchone()[0]
            if count >= MAX_CARDS:
                raise ToolkitError(409, "RECALL_LIMIT", f"最多保存 {MAX_CARDS} 张回忆卡。")
            card_id, now = uuid4().hex, _now()
            # The first look comes the next day, when the forgetting curve is steepest.
            self._db.execute(
                "INSERT INTO toolkit_recall_cards (card_id, user_id, course, prompt, answer, "
                "stage, due_on, reviews, lapses, last_reviewed_on, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, 0, ?, 0, 0, NULL, ?, ?)",
                (card_id, user_id, payload.course, payload.prompt, payload.answer,
                 (today + timedelta(days=1)).isoformat(), now, now),
            )
            return self._card(self._owned(card_id, user_id), today)

    def update(self, user_id: str, card_id: str, patch: RecallPatch) -> RecallCard:
        changes = patch.model_dump(exclude_unset=True, exclude_none=True)
        with self.accounts._lock, self._db:
            self._owned(card_id, user_id)
            if changes:
                assignments = ", ".join(f"{key} = ?" for key in changes)
                self._db.execute(
                    f"UPDATE toolkit_recall_cards SET {assignments}, updated_at = ? "
                    "WHERE card_id = ? AND user_id = ?",
                    (*changes.values(), _now(), card_id, user_id),
                )
            return self._card(self._owned(card_id, user_id), shanghai_today())

    def delete(self, user_id: str, card_id: str) -> None:
        with self.accounts._lock, self._db:
            self._owned(card_id, user_id)
            self._db.execute(
                "DELETE FROM toolkit_recall_cards WHERE card_id = ? AND user_id = ?",
                (card_id, user_id),
            )

    def review(self, user_id: str, card_id: str, grade: RecallGrade,
               today: date | None = None) -> RecallCard:
        today = today or shanghai_today()
        with self.accounts._lock, self._db:
            row = self._owned(card_id, user_id)
            # A card that is not due yet was already reviewed; a repeated tap must not
            # advance it twice.
            if date.fromisoformat(row["due_on"]) > today:
                raise ToolkitError(409, "RECALL_NOT_DUE", "这张卡已复习过，下次到期再来。")
            stage, due = next_schedule(row["stage"], grade, today)
            self._db.execute(
                "UPDATE toolkit_recall_cards SET stage = ?, due_on = ?, reviews = reviews + 1, "
                "lapses = lapses + ?, last_reviewed_on = ?, updated_at = ? "
                "WHERE card_id = ? AND user_id = ?",
                (stage, due.isoformat(), 1 if grade == "again" else 0, today.isoformat(), _now(),
                 card_id, user_id),
            )
            return self._card(self._owned(card_id, user_id), today)

    def prompt_context(self, user_id: str, today: date | None = None) -> str:
        deck = self.deck(user_id, today)
        if deck.due_count == 0:
            return ""
        courses = sorted({card.course for card in deck.due if card.course})
        scope = f"（{'、'.join(courses[:4])}）" if courses else ""
        return (f"用户今天有 {deck.due_count} 张课后回忆卡待复习{scope}。"
                "用户请你帮忙复习时，可逐张提问，不要直接给出答案；助手不能修改或评分这些卡片。")


def register_recall(app, accounts: AccountStore, current_user_dependency) -> RecallStore:
    require_user = Depends(current_user_dependency)
    recall = RecallStore(accounts)
    app.state.recall = recall

    @app.get("/api/v1/recall", response_model=RecallDeck)
    async def recall_deck(user: UserRecord = require_user):
        return recall.deck(user.user_id)

    @app.post("/api/v1/recall/cards", response_model=RecallCard,
              status_code=status.HTTP_201_CREATED)
    async def create_recall_card(payload: RecallWrite, user: UserRecord = require_user):
        return recall.create(user.user_id, payload)

    @app.patch("/api/v1/recall/cards/{card_id}", response_model=RecallCard)
    async def update_recall_card(card_id: str, payload: RecallPatch,
                                 user: UserRecord = require_user):
        return recall.update(user.user_id, card_id, payload)

    @app.delete("/api/v1/recall/cards/{card_id}", status_code=204)
    async def delete_recall_card(card_id: str, user: UserRecord = require_user):
        recall.delete(user.user_id, card_id)
        return Response(status_code=204)

    @app.post("/api/v1/recall/cards/{card_id}/reviews", response_model=RecallCard)
    async def review_recall_card(card_id: str, payload: ReviewWrite,
                                 user: UserRecord = require_user):
        return recall.review(user.user_id, card_id, payload.grade)

    return recall
