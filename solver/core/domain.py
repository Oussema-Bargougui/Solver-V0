from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class Session:
    id: str                         # "6A_MATH_0"
    class_id: str
    subject_id: str
    teacher_ids: List[str]
    allowed_room_types: List[str]
    class_size: int
    slot_duration: int = 1            # consecutive slots this session occupies
    max_consecutive_slots: int = 1


@dataclass
class Room:
    id: str
    capacity: int
    type: str


@dataclass
class Teacher:
    id: str
    name: str
    available_slots: Dict[str, List[int]]  # day -> available slot indices


@dataclass
class Class:
    id: str
    size: int
    available_days: Optional[List[str]] = None  # None = all days in config
    subject_ids: List[str] = field(default_factory=list)


@dataclass
class TimeStructure:
    days: List[str]
    slots_per_day: int
    lunch_slot: int

    @property
    def morning_slots(self) -> List[int]:
        return list(range(0, self.lunch_slot))

    @property
    def afternoon_slots(self) -> List[int]:
        return list(range(self.lunch_slot + 1, self.slots_per_day))

    @property
    def all_slots(self) -> List[int]:
        return list(range(self.slots_per_day))

    def half_day_for_slot(self, slot: int) -> str:
        return "morning" if slot < self.lunch_slot else "afternoon"

    def half_day_index(self, day: str, slot: int) -> int:
        """Returns a global half-day index for spacing calculations."""
        day_index = self.days.index(day) if day in self.days else 0
        half = 0 if slot < self.lunch_slot else 1
        return day_index * 2 + half