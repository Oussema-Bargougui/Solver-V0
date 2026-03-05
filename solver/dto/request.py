from __future__ import annotations
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, model_validator


class SlotDefinitionDTO(BaseModel):
    index: int
    start: str = "08:00"           # display only — frontend uses this
    duration_minutes: int = 50     # display only — frontend uses this


class DayScheduleDTO(BaseModel):
    slots: List[SlotDefinitionDTO]
    lunch_after_slot: Optional[int] = None  # None = no lunch/half day


class TimeConfigDTO(BaseModel):
    days: List[str]
    # New per-day schedule — replaces slots_per_day and lunch_slot
    day_schedule: Optional[Dict[str, DayScheduleDTO]] = None
    # Legacy fields kept for backward compatibility - made optional with defaults
    slots_per_day: int = Field(default=6)
    lunch_slot: int = Field(default=3)

    def get_slots_for_day(self, day: str) -> List[int]:
        """Returns list of valid slot indices for a given day."""
        if self.day_schedule and day in self.day_schedule:
            return [s.index for s in self.day_schedule[day].slots]
        elif self.slots_per_day is not None:
            return list(range(self.slots_per_day))
        return list(range(6))  # safe fallback

    def get_lunch_slot_for_day(self, day: str) -> Optional[int]:
        """Returns lunch slot index for a given day, or None."""
        if self.day_schedule and day in self.day_schedule:
            after = self.day_schedule[day].lunch_after_slot
            if after is None:
                return None
            # lunch slot = slot AFTER lunch_after_slot
            slots = self.get_slots_for_day(day)
            idx = slots.index(after) if after in slots else -1
            return slots[idx + 1] if idx + 1 < len(slots) else None
        return self.lunch_slot  # legacy fallback

    def get_all_slots(self) -> List[int]:
        """Returns maximum slot range across all days."""
        if self.day_schedule:
            all_indices = []
            for day_sched in self.day_schedule.values():
                all_indices.extend(s.index for s in day_sched.slots)
            return sorted(set(all_indices))
        elif self.slots_per_day is not None:
            return list(range(self.slots_per_day))
        return list(range(6))


class RoomDTO(BaseModel):
    id: str
    capacity: int
    type: str  # "normal" | "lab" | "gym" | "info"


class TeacherDTO(BaseModel):
    id: str
    name: str
    availability: Dict[str, List[int]]
    # availability[day] = list of AVAILABLE slot indices
    # Missing day = teacher fully unavailable that day


class SessionGroupDTO(BaseModel):
    count: int                          # how many sessions of this type per week
    slot_duration: int = 1              # consecutive slots this session occupies
    allowed_room_types: List[str]


class SubjectAssignmentDTO(BaseModel):
    subject_id: str
    teacher_ids: List[str]
    # New: supports mixed sessions (e.g. 1 lab of 2 slots + 2 theory of 1 slot)
    session_groups: Optional[List[SessionGroupDTO]] = None
    # Legacy fields kept for backward compatibility - made optional with defaults
    slots_per_week: Optional[int] = None
    slot_duration: int = 1
    allowed_room_types: Optional[List[str]] = None
    max_consecutive_slots: Optional[int] = None

    @model_validator(mode='after')
    def validate_session_config(self) -> 'SubjectAssignmentDTO':
        """Handle backward compatibility between session_groups and legacy fields."""
        # If session_groups is provided, ignore legacy fields
        if self.session_groups is not None:
            return self
        # If legacy fields are provided, validate them
        if self.slots_per_week is None:
            raise ValueError("Either session_groups or slots_per_week must be provided")
        return self

    def get_session_groups(self) -> List[SessionGroupDTO]:
        """Always returns a list of SessionGroupDTO regardless of input format."""
        if self.session_groups:
            return self.session_groups
        # Legacy format fallback
        return [SessionGroupDTO(
            count=self.slots_per_week or 1,
            slot_duration=self.slot_duration,
            allowed_room_types=self.allowed_room_types or ["normal"]
        )]


class ClassDTO(BaseModel):
    id: str
    size: int
    available_days: Optional[List[str]] = None  # None = all days in config
    subjects: List[SubjectAssignmentDTO]


class ConstraintDTO(BaseModel):
    id: str
    type: str
    scope: str
    priority: str  # "hard" | "soft"
    weight: Optional[int] = None
    payload: Dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode='after')
    def validate_weight(self) -> 'ConstraintDTO':
        if self.priority == 'soft' and self.weight is None:
            raise ValueError(f"Constraint {self.id} is soft but has no weight")
        if self.priority == 'hard':
            self.weight = None
        return self


class ConfigDTO(BaseModel):
    time: TimeConfigDTO
    rooms: List[RoomDTO]
    teachers: List[TeacherDTO]
    classes: List[ClassDTO]


class SolverConfigDTO(BaseModel):
    max_time_seconds: int = 30
    seed: int = 42
    max_attempts: int = 3


class SolverRequest(BaseModel):
    config: ConfigDTO
    constraints: List[ConstraintDTO]
    solver_config: SolverConfigDTO = Field(default_factory=SolverConfigDTO)