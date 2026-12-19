from datetime import datetime

from pydantic import BaseModel


class AccuracyCheck(BaseModel):
    id: str
    name: str
    formulas: str
    requirement: float
    unit: str
    n: int
    max: float
    mean: float


class Accuracy(BaseModel):
    generated_at: datetime
    skyfield_version: str
    reference: str
    checks: list[AccuracyCheck]
