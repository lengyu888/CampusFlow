"""Authenticated, owner-bound planning experience endpoints."""

from fastapi import Depends, FastAPI, Response
from fastapi.responses import JSONResponse

from .experience_service import ExperienceError, ExperienceService
from .experience_types import ExperienceOperation, ExperienceSnapshot


def register_experiences(app: FastAPI, service: ExperienceService, current_user_dependency) -> None:
    dependency = Depends(current_user_dependency)

    @app.get("/api/v1/experiences", response_model=ExperienceSnapshot)
    def experiences(response: Response, user=dependency):
        response.headers["Cache-Control"] = "no-store"
        return execute(lambda: service.snapshot(user.user_id))

    @app.post("/api/v1/experiences/operations", response_model=ExperienceSnapshot)
    def experience_operation(request: ExperienceOperation, response: Response, user=dependency):
        response.headers["Cache-Control"] = "no-store"
        return execute(lambda: service.operate(user.user_id, request))

    def execute(callback):
        try:
            return callback()
        except ExperienceError as exc:
            return JSONResponse(status_code=exc.status_code,
                                content={"code": exc.code, "detail": exc.detail},
                                headers={"Cache-Control": "no-store"})
