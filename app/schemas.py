from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

AngleMode = Literal["deg", "rad"]


class CalculateRequest(BaseModel):
    expression: str = Field(..., min_length=1, max_length=500, examples=["2sin(30) + √16"])
    angle_mode: AngleMode = Field("deg", description="Unidad de los ángulos: grados o radianes")
    ans: float | None = Field(None, description="Resultado anterior, usable como `ans` en la expresión")
    save: bool = Field(True, description="Si es true, el cálculo se guarda en el historial")


class CalculateResponse(BaseModel):
    expression: str
    result: float
    formatted: str
    angle_mode: AngleMode


class HistoryItem(BaseModel):
    id: int
    expression: str
    formatted: str
    result: float
    angle_mode: AngleMode
    created_at: datetime


class FunctionItem(BaseModel):
    name: str
    description: str
    example: str


class ErrorResponse(BaseModel):
    detail: str


class HealthResponse(BaseModel):
    status: str
    version: str
