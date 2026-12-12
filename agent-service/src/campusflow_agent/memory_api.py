"""Authenticated public memory management routes."""

from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse

from .memory_goal_merge import (
    GoalMergePreview,
    GoalMergeRequest,
    goal_merge_preview,
    merge_goals,
)
from .memory_store import MemoryError, MemoryStore
from .memory_types import MemoryOperation, MemoryProposalResolution, MemorySnapshot


def register_memories(
    app: FastAPI, store: MemoryStore, current_user_dependency, service=None,
) -> None:
    dependency = Depends(current_user_dependency)

    @app.get("/api/v1/memories", response_model=MemorySnapshot)
    def memories(user=dependency):
        return store.snapshot(user.user_id)

    @app.get("/api/v1/memories/goal-merges", response_model=GoalMergePreview)
    def goal_merges(user=dependency):
        return goal_merge_preview(store, user.user_id)

    @app.post("/api/v1/memories/goal-merges", response_model=MemorySnapshot)
    def merge_goal_memories(request: GoalMergeRequest, user=dependency):
        try:
            return merge_goals(store, user.user_id, request)
        except MemoryError as exc:
            return JSONResponse(status_code=exc.status_code,
                                content={"code": exc.code, "detail": exc.detail})

    @app.post("/api/v1/memories/operations", response_model=MemorySnapshot)
    def memory_operation(request: MemoryOperation, user=dependency):
        try:
            return store.operate(user.user_id, request)
        except MemoryError as exc:
            return JSONResponse(
                status_code=exc.status_code, content={"code": exc.code, "detail": exc.detail}
            )

    @app.post("/api/v1/memories/proposals/{proposal_id}/resolve", response_model=MemorySnapshot)
    def resolve_memory_proposal(
        proposal_id: str, request: MemoryProposalResolution, user=dependency,
    ):
        try:
            return (service or store).resolve_proposal(user.user_id, proposal_id, request.decision,
                                                      request.operation_id, request.base_revision)
        except MemoryError as exc:
            return JSONResponse(status_code=exc.status_code,
                                content={"code": exc.code, "detail": exc.detail})
