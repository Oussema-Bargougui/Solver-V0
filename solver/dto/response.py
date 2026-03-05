from __future__ import annotations
from typing import Dict, List, Optional
from pydantic import BaseModel


class ScheduledSession(BaseModel):
    session_id: str
    class_id: str
    subject_id: str
    teacher_id: str
    room_id: str
    day: str
    slot: int


class ConstraintViolation(BaseModel):
    constraint_id: str
    constraint_type: str
    entity: str
    details: str
    penalty: float


class SolverResponse(BaseModel):
    status: str  # "OPTIMAL"|"FEASIBLE"|"INFEASIBLE"|"TIMEOUT"|"ERROR"
    timetable: List[ScheduledSession] = []
    score: float = 0.0
    solve_time_seconds: float = 0.0
    violations: List[ConstraintViolation] = []
    sessions_count: int = 0
    message: Optional[str] = None