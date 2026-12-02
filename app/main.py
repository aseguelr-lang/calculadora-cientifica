"""Calculadora científica — API FastAPI + interfaz web estática."""

from __future__ import annotations

import os
from collections import deque
from datetime import datetime, timezone
from itertools import count
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .evaluator import FUNCTION_CATALOG, CalculationError, evaluate
from .schemas import (
    CalculateRequest,
    CalculateResponse,
    ErrorResponse,
    FunctionItem,
    HealthResponse,
    HistoryItem,
)

VERSION = "1.0.0"
STATIC_DIR = Path(__file__).parent / "static"
HISTORY_LIMIT = int(os.getenv("HISTORY_LIMIT", "50"))

app = FastAPI(
    title="Calculadora Científica",
    version=VERSION,
    description=(
        "API para evaluar expresiones matemáticas de forma segura "
        "(sin `eval`). Admite trigonometría, logaritmos, potencias, raíces, "
        "factoriales, constantes y multiplicación implícita."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "*").split(","),
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["*"],
)

# Historial en memoria (se pierde al reiniciar; suficiente para una app simple)
_history: deque[HistoryItem] = deque(maxlen=HISTORY_LIMIT)
_history_ids = count(1)
_history_lock = Lock()


# --------------------------------------------------------------------------- #
# API
# --------------------------------------------------------------------------- #

@app.get("/api/health", response_model=HealthResponse, tags=["sistema"])
def health() -> HealthResponse:
    return HealthResponse(status="ok", version=VERSION)


@app.post(
    "/api/calculate",
    response_model=CalculateResponse,
    responses={400: {"model": ErrorResponse}},
    tags=["cálculo"],
)
def calculate(payload: CalculateRequest) -> CalculateResponse:
    try:
        value, formatted = evaluate(payload.expression, payload.angle_mode, payload.ans)
    except CalculationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from None

    if payload.save:
        with _history_lock:
            _history.appendleft(
                HistoryItem(
                    id=next(_history_ids),
                    expression=payload.expression,
                    formatted=formatted,
                    result=value,
                    angle_mode=payload.angle_mode,
                    created_at=datetime.now(timezone.utc),
                )
            )

    return CalculateResponse(
        expression=payload.expression,
        result=value,
        formatted=formatted,
        angle_mode=payload.angle_mode,
    )


@app.get("/api/history", response_model=list[HistoryItem], tags=["historial"])
def get_history(limit: int = Query(20, ge=1, le=HISTORY_LIMIT)) -> list[HistoryItem]:
    with _history_lock:
        return list(_history)[:limit]


@app.delete("/api/history", status_code=status.HTTP_204_NO_CONTENT, tags=["historial"])
def clear_history() -> None:
    with _history_lock:
        _history.clear()


@app.get("/api/functions", response_model=list[FunctionItem], tags=["referencia"])
def list_functions() -> list[FunctionItem]:
    return [FunctionItem(**vars(f)) for f in FUNCTION_CATALOG]


# --------------------------------------------------------------------------- #
# Interfaz web
# --------------------------------------------------------------------------- #

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")
