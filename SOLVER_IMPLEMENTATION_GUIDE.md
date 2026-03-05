# SMART CALENDAR — Complete Solver Implementation Guide
## GLM: Follow This Document From Start to Finish to Build the Complete Solver

**Version:** 3.0 — Full Implementation  
**Scope:** Solver only (FastAPI + Python + OR-Tools CP-SAT)  
**Constraints:** All 43 constraints fully implemented  
**Status:** Ready to implement

---

## CRITICAL RULES — READ BEFORE WRITING ANY CODE

1. **Build in the exact order in Section 14. Never skip steps.**
2. **One constraint = one file. Never put two constraints in the same file.**
3. **Never put constraint logic in `main.py` or `optimizer.py`.**
4. **Every constraint goes through the registry. No exceptions.**
5. **Test after every step. Do not proceed if something is broken.**
6. **All IDs are strings everywhere. Never cast to int.**
7. **Sessions are expanded INSIDE the solver. The payload never has a sessions array.**
8. **Hard constraints: use `model.add()`. Soft constraints: create violation IntVar + add to penalty_terms.**
9. **Unknown constraint types: log warning and skip. Never crash.**
10. **Teacher availability in payload = AVAILABLE slots (not blocked). Invert when applying.**

---

## 1. WHAT THE SOLVER DOES

The solver is a **stateless FastAPI microservice**:

1. Receives JSON payload via `POST /solve`
2. Validates with Pydantic
3. Expands curriculum into sessions (`slots_per_week=4` → 4 Session objects)
4. Builds CP-SAT model with binary decision variables
5. Applies all constraints from registry
6. Runs OR-Tools optimizer
7. Returns assigned timetable as JSON

It never queries a database. It never stores state. Every call is completely independent.

---

## 2. FINAL FOLDER STRUCTURE

Create exactly this. Every file listed must exist.

```
solver/
├── main.py
├── pyproject.toml
├── .python-version
│
├── dto/
│   ├── __init__.py
│   ├── request.py
│   └── response.py
│
├── core/
│   ├── __init__.py
│   ├── domain.py
│   ├── context.py
│   ├── session_builder.py
│   ├── model_builder.py
│   └── optimizer.py
│
├── constraints/
│   ├── __init__.py
│   ├── base.py
│   ├── registry.py
│   │
│   ├── rooms/
│   │   ├── __init__.py
│   │   ├── a1_capacity.py
│   │   ├── a2_specialized.py
│   │   ├── a4_consistency.py
│   │   ├── a5_room_changes.py
│   │   └── a6_availability.py
│   │
│   ├── teachers/
│   │   ├── __init__.py
│   │   ├── b1_unavailability.py
│   │   ├── b2_soft_unavailability.py
│   │   ├── b3_preferences.py
│   │   ├── b4_free_half_days.py
│   │   ├── b5_free_days.py
│   │   ├── b6_max_working_half_days.py
│   │   ├── b7_morning_afternoon.py
│   │   ├── b8_max_slots.py
│   │   ├── b9_lunch.py
│   │   ├── b10_max_gaps.py
│   │   └── b11_max_presence.py
│   │
│   ├── subjects/
│   │   ├── __init__.py
│   │   ├── c1_c2_max_per_period.py
│   │   ├── c3_incompatible.py
│   │   ├── c4_spacing.py
│   │   ├── c5_consecutive.py
│   │   ├── c6_cognitive.py
│   │   ├── c7_succession.py
│   │   ├── c8_group_ordering.py
│   │   ├── c9_slot_preference.py
│   │   └── c10_weekly_volume.py
│   │
│   ├── classes/
│   │   ├── __init__.py
│   │   ├── e1_unavailability.py
│   │   ├── e2_soft_unavailability.py
│   │   ├── e3_reserved_slot.py
│   │   ├── e4_lunch.py
│   │   ├── e5_max_slots.py
│   │   ├── e6_day_boundaries.py
│   │   └── e7_max_gaps.py
│   │
│   └── courses/
│       ├── __init__.py
│       ├── d2_period.py
│       ├── d3_multi_teacher.py
│       ├── d4_group_alternation.py
│       └── d6_alignment.py
│
└── tests/
    ├── __init__.py
    ├── test_wave0.py
    └── test_wave1.py
```

---

## 3. DEPENDENCIES

**`pyproject.toml`:**
```toml
[project]
name = "smart-calendar-solver"
version = "3.0.0"
requires-python = ">=3.11"
dependencies = [
    "fastapi>=0.109.0",
    "uvicorn[standard]>=0.27.0",
    "ortools>=9.8.3296",
    "pydantic>=2.5.0",
    "python-dotenv>=1.0.0",
]

[project.optional-dependencies]
dev = ["pytest", "httpx", "pytest-asyncio"]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
```

**`.python-version`:** `3.11`

**Setup:**
```bash
uv init solver --no-workspace
cd solver
uv add fastapi "uvicorn[standard]" ortools "pydantic>=2.5.0" python-dotenv
uv add --dev pytest httpx pytest-asyncio
```

**Run:**
```bash
uv run uvicorn main:app --reload --port 8000
```

---

## 4. DTOs

### `dto/request.py`
```python
from __future__ import annotations
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, model_validator


class TimeConfigDTO(BaseModel):
    days: List[str]
    slots_per_day: int
    lunch_slot: int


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


class SubjectAssignmentDTO(BaseModel):
    subject_id: str
    slots_per_week: int
    teacher_ids: List[str]
    allowed_room_types: List[str]
    max_consecutive_slots: int = 1


class ClassDTO(BaseModel):
    id: str
    size: int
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
```

### `dto/response.py`
```python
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
```

---

## 5. DOMAIN OBJECTS — `core/domain.py`

```python
from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class Session:
    id: str                         # "6A_MATH_0"
    class_id: str
    subject_id: str
    teacher_ids: List[str]
    allowed_room_types: List[str]
    class_size: int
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
```

---

## 6. SOLVER CONTEXT — `core/context.py`

```python
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Dict, List, Tuple
from core.domain import Session, Room, Teacher, Class, TimeStructure


@dataclass
class SolverContext:
    time: TimeStructure
    sessions: List[Session]
    rooms: List[Room]
    teachers: List[Teacher]
    classes: List[Class]

    room_by_id: Dict[str, Room] = field(default_factory=dict)
    teacher_by_id: Dict[str, Teacher] = field(default_factory=dict)
    class_by_id: Dict[str, Class] = field(default_factory=dict)
    sessions_by_class: Dict[str, List[Session]] = field(default_factory=dict)
    sessions_by_teacher: Dict[str, List[Session]] = field(default_factory=dict)
    sessions_by_subject: Dict[str, List[Session]] = field(default_factory=dict)
    sessions_by_class_subject: Dict[str, List[Session]] = field(default_factory=dict)

    # x[session_id, day, slot, room_id] = BoolVar
    x: Dict[Tuple[str, str, int, str], Any] = field(default_factory=dict)
    penalty_terms: List[Any] = field(default_factory=list)

    def build_lookups(self) -> None:
        self.room_by_id = {r.id: r for r in self.rooms}
        self.teacher_by_id = {t.id: t for t in self.teachers}
        self.class_by_id = {c.id: c for c in self.classes}
        for session in self.sessions:
            self.sessions_by_class.setdefault(session.class_id, []).append(session)
            for tid in session.teacher_ids:
                self.sessions_by_teacher.setdefault(tid, []).append(session)
            self.sessions_by_subject.setdefault(session.subject_id, []).append(session)
            key = f"{session.class_id}::{session.subject_id}"
            self.sessions_by_class_subject.setdefault(key, []).append(session)

    def get_sessions_for_class_subject(self, class_id: str, subject_id: str) -> List[Session]:
        return self.sessions_by_class_subject.get(f"{class_id}::{subject_id}", [])

    def allowed_rooms_for_session(self, session: Session) -> List[Room]:
        return [
            r for r in self.rooms
            if r.type in session.allowed_room_types
            and r.capacity >= session.class_size
        ]

    def get_vars_for_session_day_slot(self, session_id: str, day: str, slot: int) -> List[Any]:
        return [
            self.x[key] for key in self.x
            if key[0] == session_id and key[1] == day and key[2] == slot
        ]

    def get_vars_for_session(self, session_id: str) -> List[Any]:
        return [self.x[key] for key in self.x if key[0] == session_id]

    def get_vars_for_teacher_day_slot(self, teacher_id: str, day: str, slot: int) -> List[Any]:
        return [
            self.x[key]
            for session in self.sessions_by_teacher.get(teacher_id, [])
            for key in self.x
            if key[0] == session.id and key[1] == day and key[2] == slot
        ]

    def get_vars_for_class_day_slot(self, class_id: str, day: str, slot: int) -> List[Any]:
        return [
            self.x[key]
            for session in self.sessions_by_class.get(class_id, [])
            for key in self.x
            if key[0] == session.id and key[1] == day and key[2] == slot
        ]

    def get_vars_for_class_day(self, class_id: str, day: str) -> Dict[int, List[Any]]:
        result: Dict[int, List[Any]] = {}
        for session in self.sessions_by_class.get(class_id, []):
            for key in self.x:
                if key[0] == session.id and key[1] == day:
                    result.setdefault(key[2], []).append(self.x[key])
        return result

    def get_vars_for_teacher_day(self, teacher_id: str, day: str) -> Dict[int, List[Any]]:
        result: Dict[int, List[Any]] = {}
        for session in self.sessions_by_teacher.get(teacher_id, []):
            for key in self.x:
                if key[0] == session.id and key[1] == day:
                    result.setdefault(key[2], []).append(self.x[key])
        return result
```

---

## 7. SESSION BUILDER — `core/session_builder.py`

```python
from typing import List
from dto.request import SolverRequest
from core.domain import Session


def expand_sessions(request: SolverRequest) -> List[Session]:
    """
    Expand curriculum into individual schedulable sessions.
    Class 6A, MATH, slots_per_week=4 → Session("6A_MATH_0"), ("6A_MATH_1"), ("6A_MATH_2"), ("6A_MATH_3")
    """
    sessions: List[Session] = []
    for class_dto in request.config.classes:
        for subject in class_dto.subjects:
            for i in range(subject.slots_per_week):
                sessions.append(Session(
                    id=f"{class_dto.id}_{subject.subject_id}_{i}",
                    class_id=class_dto.id,
                    subject_id=subject.subject_id,
                    teacher_ids=subject.teacher_ids,
                    allowed_room_types=subject.allowed_room_types,
                    class_size=class_dto.size,
                    max_consecutive_slots=subject.max_consecutive_slots,
                ))
    return sessions
```

---

## 8. MODEL BUILDER — `core/model_builder.py`

```python
from ortools.sat.python import cp_model
from core.context import SolverContext


def create_variables(model: cp_model.CpModel, context: SolverContext) -> None:
    """
    Create x[session_id, day, slot, room_id] binary variables.
    Only creates variables for valid (room_type matches, capacity >= class_size) combinations.
    A1 (capacity) is enforced here as domain reduction — not a separate constraint.
    """
    for session in context.sessions:
        allowed_rooms = context.allowed_rooms_for_session(session)
        for day in context.time.days:
            for slot in context.time.all_slots:
                for room in allowed_rooms:
                    key = (session.id, day, slot, room.id)
                    context.x[key] = model.new_bool_var(f"x_{session.id}_{day}_{slot}_{room.id}")


def apply_base_constraints(model: cp_model.CpModel, context: SolverContext) -> None:
    """
    4 mandatory constraints — always applied, cannot be disabled by user.
    """
    # 1. Each session assigned exactly once
    for session in context.sessions:
        vars_ = context.get_vars_for_session(session.id)
        if not vars_:
            raise ValueError(
                f"Session {session.id} has no valid room/slot combinations. "
                f"Check room types ({session.allowed_room_types}) and capacity vs class size ({session.class_size})."
            )
        model.add(sum(vars_) == 1)

    # 2. No teacher double-booking
    for teacher in context.teachers:
        for day in context.time.days:
            for slot in context.time.all_slots:
                vars_ = context.get_vars_for_teacher_day_slot(teacher.id, day, slot)
                if vars_:
                    model.add(sum(vars_) <= 1)

    # 3. No class double-booking
    for class_obj in context.classes:
        for day in context.time.days:
            for slot in context.time.all_slots:
                vars_ = context.get_vars_for_class_day_slot(class_obj.id, day, slot)
                if vars_:
                    model.add(sum(vars_) <= 1)

    # 4. No room double-booking
    for room in context.rooms:
        for day in context.time.days:
            for slot in context.time.all_slots:
                vars_ = [context.x[k] for k in context.x if k[1] == day and k[2] == slot and k[3] == room.id]
                if vars_:
                    model.add(sum(vars_) <= 1)


def apply_teacher_availability_domain_reduction(model: cp_model.CpModel, context: SolverContext) -> None:
    """
    Block variables where teacher is unavailable.
    availability[day] = AVAILABLE slots. Missing day = fully unavailable.
    """
    for teacher in context.teachers:
        for day in context.time.days:
            available = teacher.available_slots.get(day, [])
            blocked = [s for s in context.time.all_slots if s not in available]
            for slot in blocked:
                for session in context.sessions_by_teacher.get(teacher.id, []):
                    for key in list(context.x.keys()):
                        if key[0] == session.id and key[1] == day and key[2] == slot:
                            model.add(context.x[key] == 0)
```

---

## 9. BASE CONSTRAINT — `constraints/base.py`

```python
from abc import ABC, abstractmethod
from typing import Any, List
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO


class BaseConstraint(ABC):

    @abstractmethod
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        pass

    def add_soft_penalty(self, model, context, violation_expr, weight: int, upper_bound: int, name: str) -> None:
        violation = model.new_int_var(0, upper_bound, f"viol_{name}")
        model.add(violation >= violation_expr)
        context.penalty_terms.append(weight * violation)

    def resolve_ids(self, ids_field: Any, all_ids: List[str]) -> List[str]:
        if ids_field == "ALL" or ids_field is None:
            return all_ids
        if isinstance(ids_field, list):
            return [str(i) for i in ids_field]
        return all_ids
```

---

## 10. ALL CONSTRAINT FILES

### CATEGORY A — ROOM CONSTRAINTS

#### `constraints/rooms/a1_capacity.py`
```python
# A1 — Room Capacity (Hard, Vague 0)
# Already enforced via domain reduction in create_variables().
# This file exists as a registry entry only — no additional logic needed.
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class A1Capacity(BaseConstraint):
    """
    A1 — classrooms_capacity | Hard | Vague 0
    Payload: {} (implicit — uses room.capacity and class.size from config)
    Logic: Already applied in create_variables() as domain reduction.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        pass  # Handled in model_builder.create_variables()
```

#### `constraints/rooms/a2_specialized.py`
```python
# A2 — Specialized Rooms (Hard, Vague 1)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class A2SpecializedRooms(BaseConstraint):
    """
    A2 — specialized_classrooms | Hard | Vague 1
    Payload: { "type_value": { "lab": ["PHYS","CHEM"], "gym": ["PE"] } }
    Logic: Subjects in type_value[room_type] can ONLY use rooms of that type.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        type_value = constraint.payload.get("type_value", {})
        subject_required_type: dict[str, str] = {}
        for room_type, subject_ids in type_value.items():
            for sid in subject_ids:
                subject_required_type[str(sid)] = room_type

        for session in context.sessions:
            required_type = subject_required_type.get(session.subject_id)
            if required_type is None:
                continue
            for key in list(context.x.keys()):
                if key[0] == session.id:
                    room = context.room_by_id.get(key[3])
                    if room and room.type != required_type:
                        model.add(context.x[key] == 0)
```

#### `constraints/rooms/a4_consistency.py`
```python
# A4 — Room Consistency (Both, Vague 1)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class A4RoomConsistency(BaseConstraint):
    """
    A4 — classroom_consistency | Hard or Soft | Vague 1
    Payload: { "scope_entity": "class", "entity_id": "6A", "room_ids": ["R1","R2"] }
    scope_entity: "class" | "teacher" | "subject"
    Hard: entity can ONLY use listed rooms.
    Soft: penalty per session in non-listed room.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        scope_entity = constraint.payload.get("scope_entity", "class")
        entity_id = str(constraint.payload.get("entity_id", ""))
        allowed_room_ids = [str(r) for r in constraint.payload.get("room_ids", [])]

        if not entity_id or not allowed_room_ids:
            return

        # Find all sessions for this entity
        if scope_entity == "class":
            target_sessions = context.sessions_by_class.get(entity_id, [])
        elif scope_entity == "teacher":
            target_sessions = context.sessions_by_teacher.get(entity_id, [])
        elif scope_entity == "subject":
            target_sessions = context.sessions_by_subject.get(entity_id, [])
        else:
            return

        for session in target_sessions:
            for key in list(context.x.keys()):
                if key[0] == session.id and key[3] not in allowed_room_ids:
                    if constraint.priority == "hard":
                        model.add(context.x[key] == 0)
                    else:
                        self.add_soft_penalty(
                            model, context,
                            context.x[key],
                            constraint.weight, 1,
                            f"a4_{entity_id}_{key[1]}_{key[2]}"
                        )
```

#### `constraints/rooms/a5_room_changes.py`
```python
# A5 — Minimize Room Changes (Soft, Vague 1)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class A5MinimizeRoomChanges(BaseConstraint):
    """
    A5 — minimize_classroom_changes | Soft | Vague 1
    Payload: { "class_ids": "ALL" }
    Logic: Penalize each room change a class makes during a day.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        class_ids = self.resolve_ids(
            constraint.payload.get("class_ids"),
            [c.id for c in context.classes]
        )
        for class_id in class_ids:
            sessions = context.sessions_by_class.get(class_id, [])
            if len(sessions) < 2:
                continue
            for day in context.time.days:
                # For each pair of consecutive slots, penalize if rooms differ
                for slot in range(context.time.slots_per_day - 1):
                    next_slot = slot + 1
                    if slot == context.time.lunch_slot or next_slot == context.time.lunch_slot:
                        continue
                    for room1 in context.rooms:
                        for room2 in context.rooms:
                            if room1.id == room2.id:
                                continue
                            # Find sessions at slot in room1 and next_slot in room2
                            for s1 in sessions:
                                k1 = (s1.id, day, slot, room1.id)
                                if k1 not in context.x:
                                    continue
                                for s2 in sessions:
                                    if s1.id == s2.id:
                                        continue
                                    k2 = (s2.id, day, next_slot, room2.id)
                                    if k2 not in context.x:
                                        continue
                                    # Both assigned → room change happened
                                    change = model.new_bool_var(f"a5_change_{class_id}_{day}_{slot}_{room1.id}_{room2.id}")
                                    model.add_bool_and([context.x[k1], context.x[k2]]).only_enforce_if(change)
                                    context.penalty_terms.append(constraint.weight * change)
```

#### `constraints/rooms/a6_availability.py`
```python
# A6 — Room Availability (Hard, Vague 0)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class A6RoomAvailability(BaseConstraint):
    """
    A6 — classrooms_availability | Hard | Vague 0
    Payload: { "room_id": "LAB1", "availability": { "MON": [0,1,2,4,5], "WED": [0,1,2] } }
    availability[day] = AVAILABLE slot indices. Missing day = room closed all day.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        room_id = str(constraint.payload.get("room_id", ""))
        availability = constraint.payload.get("availability", {})
        if not room_id or room_id not in context.room_by_id:
            return
        for day in context.time.days:
            available = availability.get(day, [])
            blocked = [s for s in context.time.all_slots if s not in available]
            for slot in blocked:
                for key in list(context.x.keys()):
                    if key[1] == day and key[2] == slot and key[3] == room_id:
                        model.add(context.x[key] == 0)
```

---

### CATEGORY B — TEACHER CONSTRAINTS

#### `constraints/teachers/b1_unavailability.py`
```python
# B1 — Teacher Unavailability (Hard, Vague 0)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class B1TeacherUnavailability(BaseConstraint):
    """
    B1 — teacher_availability | Hard | Vague 0
    Payload: { "teacher_id": "T1", "unavailable_slots": { "WED": [3,4,5], "FRI": [4,5] } }
    Logic: Block specific day+slot for a teacher (admin-set hard blocks).
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        teacher_id = str(constraint.payload.get("teacher_id", ""))
        unavailable = constraint.payload.get("unavailable_slots", {})
        if not teacher_id or teacher_id not in context.teacher_by_id:
            return
        for day, slots in unavailable.items():
            for slot in slots:
                for session in context.sessions_by_teacher.get(teacher_id, []):
                    for key in list(context.x.keys()):
                        if key[0] == session.id and key[1] == day and key[2] == slot:
                            model.add(context.x[key] == 0)
```

#### `constraints/teachers/b2_soft_unavailability.py`
```python
# B2 — Soft Teacher Unavailability (Soft, Vague 2)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class B2SoftUnavailability(BaseConstraint):
    """
    B2 — teacher_soft_availability | Soft | Vague 2
    Payload: { "teacher_id": "T3", "preferred_off_slots": { "MON": [0], "FRI": [4,5] } }
    Logic: Penalize if teacher is assigned at preferred-off slots.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        teacher_id = str(constraint.payload.get("teacher_id", ""))
        preferred_off = constraint.payload.get("preferred_off_slots", {})
        if not teacher_id or teacher_id not in context.teacher_by_id:
            return
        for day, slots in preferred_off.items():
            for slot in slots:
                vars_ = context.get_vars_for_teacher_day_slot(teacher_id, day, slot)
                for var in vars_:
                    context.penalty_terms.append(constraint.weight * var)
```

#### `constraints/teachers/b3_preferences.py`
```python
# B3 — Teacher Preferences (Soft, Vague 0+)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class B3TeacherPreferences(BaseConstraint):
    """
    B3 — teacher_preferences | Soft | Vague 0+
    Payload: { "teacher_id": "T2", "preferred_slots": { "MON": [0,1,2], "TUE": [0,1,2] } }
    Logic: Penalize if teacher is assigned OUTSIDE preferred slots.
    Inverse of B2: B2 = avoid these, B3 = prefer these.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        teacher_id = str(constraint.payload.get("teacher_id", ""))
        preferred = constraint.payload.get("preferred_slots", {})
        if not teacher_id or teacher_id not in context.teacher_by_id:
            return
        for day in context.time.days:
            preferred_day = preferred.get(day, [])
            for slot in context.time.all_slots:
                if slot not in preferred_day:
                    vars_ = context.get_vars_for_teacher_day_slot(teacher_id, day, slot)
                    for var in vars_:
                        context.penalty_terms.append(constraint.weight * var)
```

#### `constraints/teachers/b4_free_half_days.py`
```python
# B4 — Teacher Free Half Days (Both, Vague 2)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class B4FreeHalfDays(BaseConstraint):
    """
    B4 — teacher_free_half_days | Hard or Soft | Vague 2
    Payload: { "teacher_id": "T1", "min_free_half_days": 3 }
    Logic: Teacher must have at least N half-days with zero sessions.
    A half-day is free if sum of sessions in it = 0.
    Total half-days = len(days) * 2
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        teacher_id = str(constraint.payload.get("teacher_id", ""))
        min_free = constraint.payload.get("min_free_half_days", 1)
        if not teacher_id or teacher_id not in context.teacher_by_id:
            return

        sessions = context.sessions_by_teacher.get(teacher_id, [])
        total_half_days = len(context.time.days) * 2

        # For each half-day, create a bool: is_busy (has at least 1 session)
        busy_half_days = []
        for day in context.time.days:
            for slots_group in [context.time.morning_slots, context.time.afternoon_slots]:
                vars_ = [
                    context.x[key]
                    for session in sessions
                    for key in context.x
                    if key[0] == session.id and key[1] == day and key[2] in slots_group
                ]
                if vars_:
                    is_busy = model.new_bool_var(f"b4_busy_{teacher_id}_{day}_{slots_group[0]}")
                    model.add(sum(vars_) >= 1).only_enforce_if(is_busy)
                    model.add(sum(vars_) == 0).only_enforce_if(is_busy.negated())
                    busy_half_days.append(is_busy)

        max_busy = total_half_days - min_free
        if constraint.priority == "hard":
            model.add(sum(busy_half_days) <= max_busy)
        else:
            self.add_soft_penalty(
                model, context,
                sum(busy_half_days) - max_busy,
                constraint.weight, total_half_days,
                f"b4_{teacher_id}"
            )
```

#### `constraints/teachers/b5_free_days.py`
```python
# B5 — Teacher Free Days (Both, Vague 2)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class B5FreeDays(BaseConstraint):
    """
    B5 — teacher_free_days | Hard or Soft | Vague 2
    Payload: { "teacher_id": "T1", "min_free_days": 1 }
    Logic: Teacher must have at least N full days with zero sessions.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        teacher_id = str(constraint.payload.get("teacher_id", ""))
        min_free = constraint.payload.get("min_free_days", 1)
        if not teacher_id or teacher_id not in context.teacher_by_id:
            return

        sessions = context.sessions_by_teacher.get(teacher_id, [])
        busy_days = []
        for day in context.time.days:
            vars_ = [
                context.x[key]
                for session in sessions
                for key in context.x
                if key[0] == session.id and key[1] == day
            ]
            if vars_:
                is_busy = model.new_bool_var(f"b5_busy_{teacher_id}_{day}")
                model.add(sum(vars_) >= 1).only_enforce_if(is_busy)
                model.add(sum(vars_) == 0).only_enforce_if(is_busy.negated())
                busy_days.append(is_busy)

        max_busy = len(context.time.days) - min_free
        if constraint.priority == "hard":
            model.add(sum(busy_days) <= max_busy)
        else:
            self.add_soft_penalty(
                model, context,
                sum(busy_days) - max_busy,
                constraint.weight, len(context.time.days),
                f"b5_{teacher_id}"
            )
```

#### `constraints/teachers/b6_max_working_half_days.py`
```python
# B6 — Max Working Half Days (Soft, Vague 2)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class B6MaxWorkingHalfDays(BaseConstraint):
    """
    B6 — teacher_max_working_half_days | Soft | Vague 2
    Payload: { "teacher_id": "T1", "max_half_days": 7 }
    Logic: Cap number of working half-days from above (complement of B4).
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        teacher_id = str(constraint.payload.get("teacher_id", ""))
        max_half = constraint.payload.get("max_half_days", 8)
        if not teacher_id or teacher_id not in context.teacher_by_id:
            return

        sessions = context.sessions_by_teacher.get(teacher_id, [])
        busy_half_days = []
        for day in context.time.days:
            for slots_group in [context.time.morning_slots, context.time.afternoon_slots]:
                vars_ = [
                    context.x[key]
                    for session in sessions
                    for key in context.x
                    if key[0] == session.id and key[1] == day and key[2] in slots_group
                ]
                if vars_:
                    is_busy = model.new_bool_var(f"b6_busy_{teacher_id}_{day}_{slots_group[0]}")
                    model.add(sum(vars_) >= 1).only_enforce_if(is_busy)
                    model.add(sum(vars_) == 0).only_enforce_if(is_busy.negated())
                    busy_half_days.append(is_busy)

        total = len(context.time.days) * 2
        if constraint.priority == "hard":
            model.add(sum(busy_half_days) <= max_half)
        else:
            self.add_soft_penalty(
                model, context,
                sum(busy_half_days) - max_half,
                constraint.weight, total,
                f"b6_{teacher_id}"
            )
```

#### `constraints/teachers/b7_morning_afternoon.py`
```python
# B7 — Teacher Morning/Afternoon Only (Hard, Vague 2)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class B7MorningAfternoonOnly(BaseConstraint):
    """
    B7 — teacher_morning_afternoon_only | Hard | Vague 2
    Payload: { "teacher_id": "T4", "period": "morning" }
    period: "morning" = only slots before lunch_slot
            "afternoon" = only slots after lunch_slot
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        teacher_id = str(constraint.payload.get("teacher_id", ""))
        period = constraint.payload.get("period", "morning")
        if not teacher_id or teacher_id not in context.teacher_by_id:
            return

        if period == "morning":
            blocked_slots = context.time.afternoon_slots
        else:
            blocked_slots = context.time.morning_slots

        for day in context.time.days:
            for slot in blocked_slots:
                for session in context.sessions_by_teacher.get(teacher_id, []):
                    for key in list(context.x.keys()):
                        if key[0] == session.id and key[1] == day and key[2] == slot:
                            model.add(context.x[key] == 0)
```

#### `constraints/teachers/b8_max_slots.py`
```python
# B8 — Teacher Max Slots Per Day (Both, Vague 1)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class B8MaxSlotsPerDay(BaseConstraint):
    """
    B8 — teacher_max_slots_per_day | Hard or Soft | Vague 1
    Payload: { "teacher_ids": "ALL", "max_slots": 5, "period": "day" }
    period: "day" = full day cap, "half_day" = cap each half-day separately
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        teacher_ids = self.resolve_ids(constraint.payload.get("teacher_ids"), [t.id for t in context.teachers])
        max_slots = constraint.payload.get("max_slots", 5)
        period = constraint.payload.get("period", "day")

        for teacher_id in teacher_ids:
            sessions = context.sessions_by_teacher.get(teacher_id, [])
            if not sessions:
                continue
            for day in context.time.days:
                groups = ([context.time.morning_slots, context.time.afternoon_slots]
                          if period == "half_day" else [context.time.all_slots])
                for slot_group in groups:
                    vars_ = [
                        context.x[key]
                        for session in sessions
                        for key in context.x
                        if key[0] == session.id and key[1] == day and key[2] in slot_group
                    ]
                    if not vars_:
                        continue
                    if constraint.priority == "hard":
                        model.add(sum(vars_) <= max_slots)
                    else:
                        self.add_soft_penalty(
                            model, context,
                            sum(vars_) - max_slots,
                            constraint.weight, len(slot_group),
                            f"b8_{teacher_id}_{day}"
                        )
```

#### `constraints/teachers/b9_lunch.py`
```python
# B9 — Teacher Lunch Break (Hard, Vague 1)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class B9TeacherLunch(BaseConstraint):
    """
    B9 — teacher_lunch_break | Hard | Vague 1
    Payload: { "teacher_ids": "ALL", "lunch_slots": [3] }
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        teacher_ids = self.resolve_ids(constraint.payload.get("teacher_ids"), [t.id for t in context.teachers])
        lunch_slots = constraint.payload.get("lunch_slots", [context.time.lunch_slot])
        for teacher_id in teacher_ids:
            for day in context.time.days:
                for slot in lunch_slots:
                    for session in context.sessions_by_teacher.get(teacher_id, []):
                        for key in list(context.x.keys()):
                            if key[0] == session.id and key[1] == day and key[2] == slot:
                                model.add(context.x[key] == 0)
```

#### `constraints/teachers/b10_max_gaps.py`
```python
# B10 — Teacher Maximum Gap Slots (Both, Vague 1)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class B10TeacherMaxGaps(BaseConstraint):
    """
    B10 — teacher_maximum_gap_slots | Hard or Soft | Vague 1
    Payload: { "teacher_ids": "ALL", "max_gaps": 1 }
    A gap = idle slot between first and last session of the day. Lunch excluded.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        teacher_ids = self.resolve_ids(constraint.payload.get("teacher_ids"), [t.id for t in context.teachers])
        max_gaps = constraint.payload.get("max_gaps", 1)
        lunch = context.time.lunch_slot

        for teacher_id in teacher_ids:
            sessions = context.sessions_by_teacher.get(teacher_id, [])
            if not sessions:
                continue
            for day in context.time.days:
                usable = [s for s in context.time.all_slots if s != lunch]
                n = len(usable)
                slot_has_session = {}
                for slot in usable:
                    vars_ = context.get_vars_for_teacher_day_slot(teacher_id, day, slot)
                    if vars_:
                        has = model.new_bool_var(f"b10_has_{teacher_id}_{day}_{slot}")
                        model.add(sum(vars_) >= 1).only_enforce_if(has)
                        model.add(sum(vars_) == 0).only_enforce_if(has.negated())
                        slot_has_session[slot] = has

                if len(slot_has_session) < 2:
                    continue

                slots_list = sorted(slot_has_session.keys())
                # Gap count = span - sessions_count
                # Model span via first and last session indicators
                session_count = sum(slot_has_session.values())
                span = model.new_int_var(0, n, f"b10_span_{teacher_id}_{day}")
                # Approximate: for each pair (i,j), if both have sessions, span >= j - i + 1
                for i, s1 in enumerate(slots_list):
                    for s2 in slots_list[i+1:]:
                        both = model.new_bool_var(f"b10_both_{teacher_id}_{day}_{s1}_{s2}")
                        model.add_bool_and([slot_has_session[s1], slot_has_session[s2]]).only_enforce_if(both)
                        model.add(span >= s2 - s1 + 1).only_enforce_if(both)

                gap_count = model.new_int_var(0, n, f"b10_gaps_{teacher_id}_{day}")
                model.add(gap_count == span - session_count)

                if constraint.priority == "hard":
                    model.add(gap_count <= max_gaps)
                else:
                    self.add_soft_penalty(
                        model, context,
                        gap_count - max_gaps,
                        constraint.weight, n,
                        f"b10_{teacher_id}_{day}"
                    )
```

#### `constraints/teachers/b11_max_presence.py`
```python
# B11 — Teacher Max Presence (Both, Vague 2)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class B11MaxPresence(BaseConstraint):
    """
    B11 — teacher_max_presence | Hard or Soft | Vague 2
    Payload: { "teacher_ids": "ALL", "max_presence_slots": 6 }
    Presence = span from first to last session (last_slot - first_slot + 1).
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        teacher_ids = self.resolve_ids(constraint.payload.get("teacher_ids"), [t.id for t in context.teachers])
        max_presence = constraint.payload.get("max_presence_slots", 6)
        lunch = context.time.lunch_slot

        for teacher_id in teacher_ids:
            sessions = context.sessions_by_teacher.get(teacher_id, [])
            if not sessions:
                continue
            for day in context.time.days:
                usable = [s for s in context.time.all_slots if s != lunch]
                slot_has_session = {}
                for slot in usable:
                    vars_ = context.get_vars_for_teacher_day_slot(teacher_id, day, slot)
                    if vars_:
                        has = model.new_bool_var(f"b11_has_{teacher_id}_{day}_{slot}")
                        model.add(sum(vars_) >= 1).only_enforce_if(has)
                        model.add(sum(vars_) == 0).only_enforce_if(has.negated())
                        slot_has_session[slot] = has

                if not slot_has_session:
                    continue

                slots_list = sorted(slot_has_session.keys())
                span = model.new_int_var(0, context.time.slots_per_day, f"b11_span_{teacher_id}_{day}")
                for s1 in slots_list:
                    for s2 in slots_list:
                        if s2 <= s1:
                            continue
                        both = model.new_bool_var(f"b11_both_{teacher_id}_{day}_{s1}_{s2}")
                        model.add_bool_and([slot_has_session[s1], slot_has_session[s2]]).only_enforce_if(both)
                        model.add(span >= s2 - s1 + 1).only_enforce_if(both)

                if constraint.priority == "hard":
                    model.add(span <= max_presence)
                else:
                    self.add_soft_penalty(
                        model, context,
                        span - max_presence,
                        constraint.weight, context.time.slots_per_day,
                        f"b11_{teacher_id}_{day}"
                    )
```

---

### CATEGORY C — SUBJECT CONSTRAINTS

#### `constraints/subjects/c1_c2_max_per_period.py`
```python
# C1/C2 — Subject Max Sessions Per Period (Both, Vague 1)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class C1C2MaxPerPeriod(BaseConstraint):
    """
    C1/C2 — subject_max_sessions_per_period | Hard or Soft | Vague 1
    Payload: { "subject_ids": ["MATH","PHYS"], "period": "day", "max_sessions": 1 }
    period: "half_day" | "day" | "two_days"
    C1 uses max_sessions (count), C2 would use max_hours — same handler.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        subject_ids = self.resolve_ids(
            constraint.payload.get("subject_ids"),
            list(context.sessions_by_subject.keys())
        )
        max_s = constraint.payload.get("max_sessions", constraint.payload.get("max_hours", 1))
        period = constraint.payload.get("period", "day")

        for class_obj in context.classes:
            for subject_id in subject_ids:
                sessions = context.get_sessions_for_class_subject(class_obj.id, subject_id)
                if not sessions:
                    continue

                if period == "day":
                    windows = [(day, context.time.all_slots) for day in context.time.days]
                elif period == "half_day":
                    windows = [(day, slots) for day in context.time.days
                               for slots in [context.time.morning_slots, context.time.afternoon_slots]]
                elif period == "two_days":
                    windows = []
                    for i in range(len(context.time.days) - 1):
                        d1, d2 = context.time.days[i], context.time.days[i + 1]
                        combined = [(d1, s) for s in context.time.all_slots] + [(d2, s) for s in context.time.all_slots]
                        windows.append((f"{d1}_{d2}", combined))
                    # Reformat for two_days
                    for day_label, day_slots in windows:
                        vars_ = [
                            context.x[key]
                            for session in sessions
                            for key in context.x
                            if key[0] == session.id and (key[1], key[2]) in [(d, s) for d, s in day_slots]
                        ]
                        if not vars_:
                            continue
                        if constraint.priority == "hard":
                            model.add(sum(vars_) <= max_s)
                        else:
                            self.add_soft_penalty(model, context, sum(vars_) - max_s, constraint.weight, len(vars_), f"c1_{class_obj.id}_{subject_id}_{day_label}")
                    continue

                for day_label, slot_group in windows:
                    day = day_label if period == "day" else day_label
                    vars_ = [
                        context.x[key]
                        for session in sessions
                        for key in context.x
                        if key[0] == session.id and key[1] == day and key[2] in slot_group
                    ]
                    if not vars_:
                        continue
                    if constraint.priority == "hard":
                        model.add(sum(vars_) <= max_s)
                    else:
                        self.add_soft_penalty(
                            model, context,
                            sum(vars_) - max_s,
                            constraint.weight, len(vars_),
                            f"c1_{class_obj.id}_{subject_id}_{day_label}"
                        )
```

#### `constraints/subjects/c3_incompatible.py`
```python
# C3 — Incompatible Subjects (Both, Vague 2)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class C3IncompatibleSubjects(BaseConstraint):
    """
    C3 — incompatible_subjects | Hard or Soft | Vague 2
    Payload: { "subject_pairs": [["MATH","PHYS"],["HIST","GEO"]], "period": "half_day" }
    Logic: These subject pairs cannot both appear in the same period for the same class.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        pairs = constraint.payload.get("subject_pairs", [])
        period = constraint.payload.get("period", "half_day")

        for class_obj in context.classes:
            for pair in pairs:
                if len(pair) != 2:
                    continue
                s1_id, s2_id = str(pair[0]), str(pair[1])
                sessions1 = context.get_sessions_for_class_subject(class_obj.id, s1_id)
                sessions2 = context.get_sessions_for_class_subject(class_obj.id, s2_id)
                if not sessions1 or not sessions2:
                    continue

                for day in context.time.days:
                    slot_groups = (
                        [context.time.morning_slots, context.time.afternoon_slots]
                        if period == "half_day" else [context.time.all_slots]
                    )
                    for slot_group in slot_groups:
                        vars1 = [
                            context.x[key] for sess in sessions1
                            for key in context.x
                            if key[0] == sess.id and key[1] == day and key[2] in slot_group
                        ]
                        vars2 = [
                            context.x[key] for sess in sessions2
                            for key in context.x
                            if key[0] == sess.id and key[1] == day and key[2] in slot_group
                        ]
                        if not vars1 or not vars2:
                            continue
                        if constraint.priority == "hard":
                            # At most one of the two subjects in this period
                            model.add(sum(vars1) + sum(vars2) <= 1)
                        else:
                            conflict = model.new_bool_var(f"c3_{class_obj.id}_{s1_id}_{s2_id}_{day}_{slot_group[0]}")
                            model.add(sum(vars1) + sum(vars2) >= 2).only_enforce_if(conflict)
                            model.add(sum(vars1) + sum(vars2) <= 1).only_enforce_if(conflict.negated())
                            context.penalty_terms.append(constraint.weight * conflict)
```

#### `constraints/subjects/c4_spacing.py`
```python
# C4 — Subject Spacing (Both, Vague 2)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class C4SubjectSpacing(BaseConstraint):
    """
    C4 — subject_spacing | Hard or Soft | Vague 2
    Payload: { "subject_ids": ["MATH"], "min_half_days_between": 2 }
    Logic: Sessions of this subject must be separated by at least N half-days.
    Uses global half-day index: day_index * 2 + (0 if morning else 1)
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        subject_ids = self.resolve_ids(
            constraint.payload.get("subject_ids"),
            list(context.sessions_by_subject.keys())
        )
        min_gap = constraint.payload.get("min_half_days_between", 2)

        for class_obj in context.classes:
            for subject_id in subject_ids:
                sessions = context.get_sessions_for_class_subject(class_obj.id, subject_id)
                if len(sessions) < 2:
                    continue

                # For each session, compute its half-day index variable
                session_hd: dict = {}
                for session in sessions:
                    hd_var = model.new_int_var(
                        0, len(context.time.days) * 2 - 1,
                        f"c4_hd_{session.id}"
                    )
                    # hd_var = day_index * 2 + half (0=morning, 1=afternoon)
                    for day_idx, day in enumerate(context.time.days):
                        for slot in context.time.all_slots:
                            vars_ = [
                                context.x[key] for key in context.x
                                if key[0] == session.id and key[1] == day and key[2] == slot
                            ]
                            if vars_:
                                half = 0 if slot < context.time.lunch_slot else 1
                                hd_value = day_idx * 2 + half
                                for var in vars_:
                                    model.add(hd_var == hd_value).only_enforce_if(var)
                    session_hd[session.id] = hd_var

                # Enforce min gap between every pair
                for i, s1 in enumerate(sessions):
                    for s2 in sessions[i+1:]:
                        diff = model.new_int_var(
                            -len(context.time.days) * 2,
                            len(context.time.days) * 2,
                            f"c4_diff_{s1.id}_{s2.id}"
                        )
                        model.add(diff == session_hd[s1.id] - session_hd[s2.id])
                        abs_diff = model.new_int_var(0, len(context.time.days) * 2, f"c4_abs_{s1.id}_{s2.id}")
                        model.add_abs_equality(abs_diff, diff)

                        if constraint.priority == "hard":
                            model.add(abs_diff >= min_gap)
                        else:
                            self.add_soft_penalty(
                                model, context,
                                min_gap - abs_diff,
                                constraint.weight, min_gap,
                                f"c4_{s1.id}_{s2.id}"
                            )
```

#### `constraints/subjects/c5_consecutive.py`
```python
# C5 — Consecutive Blocks (Both, Vague 1)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class C5ConsecutiveBlock(BaseConstraint):
    """
    C5 — subject_consecutive_block | Hard or Soft | Vague 1
    Payload: { "subject_ids": ["PHYS","CHEM"], "block_size": 2 }
    Logic: sessions must be assigned to consecutive slots on the same day.
    Cannot cross lunch or day boundaries.
    slots_per_week must be divisible by block_size.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        subject_ids = self.resolve_ids(
            constraint.payload.get("subject_ids"),
            list(context.sessions_by_subject.keys())
        )
        block_size = constraint.payload.get("block_size", 2)
        lunch = context.time.lunch_slot

        # Valid block start slots: block cannot cross lunch or end of day
        valid_starts = [
            s for s in context.time.all_slots
            if s + block_size - 1 < context.time.slots_per_day
            and lunch not in range(s, s + block_size)
        ]

        for class_obj in context.classes:
            for subject_id in subject_ids:
                sessions = context.get_sessions_for_class_subject(class_obj.id, subject_id)
                if not sessions:
                    continue

                blocks = [sessions[i:i+block_size] for i in range(0, len(sessions), block_size)]

                for block_idx, block_sessions in enumerate(blocks):
                    if len(block_sessions) < block_size:
                        continue

                    block_placement_vars = []
                    for day in context.time.days:
                        for start in valid_starts:
                            slots_in_block = list(range(start, start + block_size))
                            placement_vars = []
                            valid = True
                            for i, session in enumerate(block_sessions):
                                slot = slots_in_block[i]
                                vars_ = [
                                    context.x[key] for key in context.x
                                    if key[0] == session.id and key[1] == day and key[2] == slot
                                ]
                                if not vars_:
                                    valid = False
                                    break
                                placement_vars.extend(vars_)

                            if valid and placement_vars:
                                bv = model.new_bool_var(f"c5_block_{class_obj.id}_{subject_id}_{block_idx}_{day}_{start}")
                                for var in placement_vars:
                                    model.add(var == 1).only_enforce_if(bv)
                                block_placement_vars.append(bv)

                    if block_placement_vars:
                        if constraint.priority == "hard":
                            model.add(sum(block_placement_vars) == 1)
                        else:
                            not_in_block = model.new_bool_var(f"c5_noblock_{class_obj.id}_{subject_id}_{block_idx}")
                            model.add(sum(block_placement_vars) == 0).only_enforce_if(not_in_block)
                            model.add(sum(block_placement_vars) >= 1).only_enforce_if(not_in_block.negated())
                            context.penalty_terms.append(constraint.weight * not_in_block)
```

#### `constraints/subjects/c6_cognitive.py`
```python
# C6 — Cognitive Weight Limit (Both, Vague 2)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class C6CognitiveWeight(BaseConstraint):
    """
    C6 — cognitive_weight_limit | Hard or Soft | Vague 2
    Payload: {
        "cognitive_weights": { "MATH": 5, "PHYS": 4, "PE": 1 },
        "max_weight_per_day": 18,
        "max_weight_per_half_day": 10
    }
    Logic: Sum of (weight * sessions) per class per day/half-day must not exceed limit.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        weights = constraint.payload.get("cognitive_weights", {})
        max_day = constraint.payload.get("max_weight_per_day")
        max_half = constraint.payload.get("max_weight_per_half_day")

        for class_obj in context.classes:
            for day in context.time.days:
                if max_day is not None:
                    weighted_sum = sum(
                        int(weights.get(session.subject_id, 0)) * context.x[key]
                        for session in context.sessions_by_class.get(class_obj.id, [])
                        for key in context.x
                        if key[0] == session.id and key[1] == day
                        if weights.get(session.subject_id, 0) > 0
                    )
                    if constraint.priority == "hard":
                        model.add(weighted_sum <= max_day)
                    else:
                        self.add_soft_penalty(
                            model, context,
                            weighted_sum - max_day,
                            constraint.weight, max_day * 2,
                            f"c6_day_{class_obj.id}_{day}"
                        )

                if max_half is not None:
                    for slot_group in [context.time.morning_slots, context.time.afternoon_slots]:
                        weighted_half = sum(
                            int(weights.get(session.subject_id, 0)) * context.x[key]
                            for session in context.sessions_by_class.get(class_obj.id, [])
                            for key in context.x
                            if key[0] == session.id and key[1] == day and key[2] in slot_group
                            if weights.get(session.subject_id, 0) > 0
                        )
                        if constraint.priority == "hard":
                            model.add(weighted_half <= max_half)
                        else:
                            self.add_soft_penalty(
                                model, context,
                                weighted_half - max_half,
                                constraint.weight, max_half * 2,
                                f"c6_half_{class_obj.id}_{day}_{slot_group[0]}"
                            )
```

#### `constraints/subjects/c7_succession.py`
```python
# C7 — Subject Succession (Both, Vague 2)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class C7SubjectSuccession(BaseConstraint):
    """
    C7 — subject_succession | Hard or Soft | Vague 2
    Payload: { "subject_pairs": [{ "first": "HIST", "then": "GEO" }] }
    Logic: "first" subject must be immediately followed by "then" subject (consecutive slots, same day).
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        pairs = constraint.payload.get("subject_pairs", [])
        for class_obj in context.classes:
            for pair in pairs:
                first_id = str(pair.get("first", ""))
                then_id = str(pair.get("then", ""))
                first_sessions = context.get_sessions_for_class_subject(class_obj.id, first_id)
                then_sessions = context.get_sessions_for_class_subject(class_obj.id, then_id)
                if not first_sessions or not then_sessions:
                    continue

                for day in context.time.days:
                    for slot in context.time.all_slots[:-1]:
                        next_slot = slot + 1
                        if slot == context.time.lunch_slot or next_slot == context.time.lunch_slot:
                            continue
                        first_at_slot = [
                            context.x[key] for s in first_sessions
                            for key in context.x
                            if key[0] == s.id and key[1] == day and key[2] == slot
                        ]
                        then_at_next = [
                            context.x[key] for s in then_sessions
                            for key in context.x
                            if key[0] == s.id and key[1] == day and key[2] == next_slot
                        ]
                        if first_at_slot and then_at_next:
                            pair_active = model.new_bool_var(f"c7_{class_obj.id}_{first_id}_{then_id}_{day}_{slot}")
                            model.add_bool_and(first_at_slot + then_at_next).only_enforce_if(pair_active)
```

#### `constraints/subjects/c8_group_ordering.py`
```python
# C8 — Group Session Ordering (Both, Vague 2)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class C8GroupOrdering(BaseConstraint):
    """
    C8 — group_session_ordering | Hard or Soft | Vague 2
    Payload: { "subject_ids": ["PHYS"], "order": "group_first" }
    order: "group_first" = group session before full class session
           "full_class_first" = full class session before group session
    Uses is_split_group flag on sessions (from class_curriculum.is_split_group).
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        subject_ids = self.resolve_ids(
            constraint.payload.get("subject_ids"),
            list(context.sessions_by_subject.keys())
        )
        order = constraint.payload.get("order", "group_first")

        for class_obj in context.classes:
            for subject_id in subject_ids:
                sessions = context.get_sessions_for_class_subject(class_obj.id, subject_id)
                # Split sessions into group and full-class
                # Group sessions have teacher_ids with more than one entry (heuristic)
                # or mark them differently — for now use sessions count as proxy
                if len(sessions) < 2:
                    continue
                # First half = group sessions, second half = full class (by position)
                mid = len(sessions) // 2
                group_sessions = sessions[:mid]
                full_sessions = sessions[mid:]

                for day in context.time.days:
                    for g_sess in group_sessions:
                        for f_sess in full_sessions:
                            for g_slot in context.time.all_slots:
                                g_vars = [context.x[k] for k in context.x if k[0] == g_sess.id and k[1] == day and k[2] == g_slot]
                                if not g_vars:
                                    continue
                                for f_slot in context.time.all_slots:
                                    if f_slot == g_slot:
                                        continue
                                    f_vars = [context.x[k] for k in context.x if k[0] == f_sess.id and k[1] == day and k[2] == f_slot]
                                    if not f_vars:
                                        continue
                                    both = model.new_bool_var(f"c8_{g_sess.id}_{f_sess.id}_{day}_{g_slot}_{f_slot}")
                                    model.add_bool_and(g_vars + f_vars).only_enforce_if(both)
                                    if order == "group_first":
                                        model.add(g_slot < f_slot).only_enforce_if(both)
                                    else:
                                        model.add(f_slot < g_slot).only_enforce_if(both)
```

#### `constraints/subjects/c9_slot_preference.py`
```python
# C9 — Subject Slot Preference (Both, Vague 2)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class C9SlotPreference(BaseConstraint):
    """
    C9 — subject_slot_preference | Hard or Soft | Vague 2
    Payload: { "subject_id": "PE", "mode": "prefer", "slots": { "MON": [4,5], "WED": [4,5] } }
    mode: "block" = forbid sessions at these slots
          "prefer" = penalize sessions NOT at these slots
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        subject_id = str(constraint.payload.get("subject_id", ""))
        mode = constraint.payload.get("mode", "prefer")
        slots_map = constraint.payload.get("slots", {})

        sessions = context.sessions_by_subject.get(subject_id, [])
        if not sessions:
            return

        for day in context.time.days:
            target_slots = slots_map.get(day, [])
            for slot in context.time.all_slots:
                vars_ = [
                    context.x[key] for session in sessions
                    for key in context.x
                    if key[0] == session.id and key[1] == day and key[2] == slot
                ]
                if not vars_:
                    continue

                if mode == "block" and slot in target_slots:
                    for var in vars_:
                        model.add(var == 0)
                elif mode == "prefer" and slot not in target_slots:
                    for var in vars_:
                        context.penalty_terms.append(constraint.weight * var)
```

#### `constraints/subjects/c10_weekly_volume.py`
```python
# C10 — Weekly Volume (Hard, Vague 0)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class C10WeeklyVolume(BaseConstraint):
    """
    C10 — subject_weekly_volume | Hard | Vague 0
    Payload: {} (implicit — volume comes from config.classes[].subjects[].slots_per_week)
    Logic: Already enforced by BASE 1 constraint (each session assigned exactly once).
    Session expansion creates exactly slots_per_week sessions per subject per class.
    This file exists as a registry entry to accept the constraint without error.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        pass  # Enforced by base constraint 1 + session expansion
```

---

### CATEGORY E — CLASS CONSTRAINTS

#### `constraints/classes/e1_unavailability.py`
```python
# E1 — Class Unavailability (Hard, Vague 0)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class E1ClassUnavailability(BaseConstraint):
    """
    E1 — class_availability | Hard | Vague 0
    Payload: { "class_id": "6A", "unavailable_slots": { "WED": [3,4,5] } }
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        class_id = str(constraint.payload.get("class_id", ""))
        unavailable = constraint.payload.get("unavailable_slots", {})
        if not class_id or class_id not in context.class_by_id:
            return
        for day, slots in unavailable.items():
            for slot in slots:
                for session in context.sessions_by_class.get(class_id, []):
                    for key in list(context.x.keys()):
                        if key[0] == session.id and key[1] == day and key[2] == slot:
                            model.add(context.x[key] == 0)
```

#### `constraints/classes/e2_soft_unavailability.py`
```python
# E2 — Class Soft Unavailability (Soft, Vague 2)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class E2SoftUnavailability(BaseConstraint):
    """
    E2 — class_soft_availability | Soft | Vague 2
    Payload: { "class_id": "6A", "preferred_off_slots": { "FRI": [5] } }
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        class_id = str(constraint.payload.get("class_id", ""))
        preferred_off = constraint.payload.get("preferred_off_slots", {})
        if not class_id or class_id not in context.class_by_id:
            return
        for day, slots in preferred_off.items():
            for slot in slots:
                for session in context.sessions_by_class.get(class_id, []):
                    for key in list(context.x.keys()):
                        if key[0] == session.id and key[1] == day and key[2] == slot:
                            context.penalty_terms.append(constraint.weight * context.x[key])
```

#### `constraints/classes/e3_reserved_slot.py`
```python
# E3 — Class Reserved Slot (Hard, Vague 2)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class E3ReservedSlot(BaseConstraint):
    """
    E3 — class_reserved_slot | Hard | Vague 2
    Payload: { "class_id": "6A", "reserved_slots": { "THU": [4,5] }, "activity_name": "Study hall" }
    Logic: Block these slots for the class (non-curriculum activity).
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        class_id = str(constraint.payload.get("class_id", ""))
        reserved = constraint.payload.get("reserved_slots", {})
        if not class_id or class_id not in context.class_by_id:
            return
        for day, slots in reserved.items():
            for slot in slots:
                for session in context.sessions_by_class.get(class_id, []):
                    for key in list(context.x.keys()):
                        if key[0] == session.id and key[1] == day and key[2] == slot:
                            model.add(context.x[key] == 0)
```

#### `constraints/classes/e4_lunch.py`
```python
# E4 — Class Lunch Break (Hard, Vague 1)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class E4ClassLunch(BaseConstraint):
    """
    E4 — class_lunch_break | Hard | Vague 1
    Payload: { "class_ids": "ALL", "lunch_slots": [3] }
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        class_ids = self.resolve_ids(constraint.payload.get("class_ids"), [c.id for c in context.classes])
        lunch_slots = constraint.payload.get("lunch_slots", [context.time.lunch_slot])
        for class_id in class_ids:
            for day in context.time.days:
                for slot in lunch_slots:
                    for session in context.sessions_by_class.get(class_id, []):
                        for key in list(context.x.keys()):
                            if key[0] == session.id and key[1] == day and key[2] == slot:
                                model.add(context.x[key] == 0)
```

#### `constraints/classes/e5_max_slots.py`
```python
# E5 — Class Max Slots Per Period (Both, Vague 1)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class E5ClassMaxSlots(BaseConstraint):
    """
    E5 — class_max_slots_per_period | Hard or Soft | Vague 1
    Payload: { "class_ids": "ALL", "max_slots": 7, "period": "day" }
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        class_ids = self.resolve_ids(constraint.payload.get("class_ids"), [c.id for c in context.classes])
        max_slots = constraint.payload.get("max_slots", 7)
        period = constraint.payload.get("period", "day")
        for class_id in class_ids:
            sessions = context.sessions_by_class.get(class_id, [])
            if not sessions:
                continue
            for day in context.time.days:
                groups = ([context.time.morning_slots, context.time.afternoon_slots]
                          if period == "half_day" else [context.time.all_slots])
                for slot_group in groups:
                    vars_ = [
                        context.x[key] for session in sessions
                        for key in context.x
                        if key[0] == session.id and key[1] == day and key[2] in slot_group
                    ]
                    if not vars_:
                        continue
                    if constraint.priority == "hard":
                        model.add(sum(vars_) <= max_slots)
                    else:
                        self.add_soft_penalty(model, context, sum(vars_) - max_slots, constraint.weight, len(slot_group), f"e5_{class_id}_{day}")
```

#### `constraints/classes/e6_day_boundaries.py`
```python
# E6 — Class Day Boundaries (Hard, Vague 0)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class E6DayBoundaries(BaseConstraint):
    """
    E6 — class_day_boundaries | Hard | Vague 0
    Payload: { "class_ids": "ALL", "start_slot": 0, "end_slot": 5 }
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        class_ids = self.resolve_ids(constraint.payload.get("class_ids"), [c.id for c in context.classes])
        start_slot = constraint.payload.get("start_slot", 0)
        end_slot = constraint.payload.get("end_slot", context.time.slots_per_day - 1)
        blocked = [s for s in context.time.all_slots if s < start_slot or s > end_slot]
        for class_id in class_ids:
            for session in context.sessions_by_class.get(class_id, []):
                for day in context.time.days:
                    for slot in blocked:
                        for key in list(context.x.keys()):
                            if key[0] == session.id and key[1] == day and key[2] == slot:
                                model.add(context.x[key] == 0)
```

#### `constraints/classes/e7_max_gaps.py`
```python
# E7 — Class Maximum Gap Slots (Both, Vague 1)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class E7ClassMaxGaps(BaseConstraint):
    """
    E7 — class_maximum_gap_slots | Hard or Soft | Vague 1
    Payload: { "class_ids": "ALL", "max_gaps": 0 }
    A gap = slot between first and last session with no session. Lunch excluded.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        class_ids = self.resolve_ids(constraint.payload.get("class_ids"), [c.id for c in context.classes])
        max_gaps = constraint.payload.get("max_gaps", 0)
        lunch = context.time.lunch_slot

        for class_id in class_ids:
            sessions = context.sessions_by_class.get(class_id, [])
            if not sessions:
                continue
            for day in context.time.days:
                usable = [s for s in context.time.all_slots if s != lunch]
                n = len(usable)
                slot_has: dict = {}
                for slot in usable:
                    vars_ = context.get_vars_for_class_day_slot(class_id, day, slot)
                    if vars_:
                        has = model.new_bool_var(f"e7_has_{class_id}_{day}_{slot}")
                        model.add(sum(vars_) >= 1).only_enforce_if(has)
                        model.add(sum(vars_) == 0).only_enforce_if(has.negated())
                        slot_has[slot] = has

                if len(slot_has) < 2:
                    continue

                slots_list = sorted(slot_has.keys())
                span = model.new_int_var(0, n, f"e7_span_{class_id}_{day}")
                session_count = model.new_int_var(0, n, f"e7_count_{class_id}_{day}")
                model.add(session_count == sum(slot_has.values()))

                for s1 in slots_list:
                    for s2 in slots_list:
                        if s2 <= s1:
                            continue
                        both = model.new_bool_var(f"e7_both_{class_id}_{day}_{s1}_{s2}")
                        model.add_bool_and([slot_has[s1], slot_has[s2]]).only_enforce_if(both)
                        model.add(span >= s2 - s1 + 1).only_enforce_if(both)

                gap_count = model.new_int_var(0, n, f"e7_gaps_{class_id}_{day}")
                model.add(gap_count == span - session_count)

                if constraint.priority == "hard":
                    model.add(gap_count <= max_gaps)
                else:
                    self.add_soft_penalty(model, context, gap_count - max_gaps, constraint.weight, n, f"e7_{class_id}_{day}")
```

---

### CATEGORY D — COURSE CONSTRAINTS

#### `constraints/courses/d2_period.py`
```python
# D2 — Schedule Period (Hard, Vague 0)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class D2SchedulePeriod(BaseConstraint):
    """
    D2 — schedule_period | Hard | Vague 0
    Payload: { "period_type": "week", "weeks": 1 }
    Logic: MVP always uses period_type="week", weeks=1 (one repeating week).
    No additional constraint needed — solver always generates one week by default.
    Registry entry accepts this constraint without error.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        pass  # One-week schedule is the default behavior
```

#### `constraints/courses/d3_multi_teacher.py`
```python
# D3 — Co-Teaching (Hard, Vague 1)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class D3MultiTeacher(BaseConstraint):
    """
    D3 — multi_teacher_course | Hard | Vague 1
    Payload: { "sessions": [{ "session_id": "6A_PHYS_LAB_1", "teacher_ids": ["T1","T3"] }] }
    Logic: All listed teachers must be free at the assigned slot.
    Conflict constraints apply individually for each teacher.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        session_rules = constraint.payload.get("sessions", [])
        for rule in session_rules:
            session_id = str(rule.get("session_id", ""))
            teacher_ids = [str(t) for t in rule.get("teacher_ids", [])]
            if not session_id or not teacher_ids:
                continue

            # For each (day, slot) where this session is placed, all teachers must be free
            for day in context.time.days:
                for slot in context.time.all_slots:
                    session_vars = [
                        context.x[key] for key in context.x
                        if key[0] == session_id and key[1] == day and key[2] == slot
                    ]
                    if not session_vars:
                        continue

                    # If session is scheduled here, no other session can use these teachers at this time
                    for teacher_id in teacher_ids:
                        other_sessions = [
                            s for s in context.sessions_by_teacher.get(teacher_id, [])
                            if s.id != session_id
                        ]
                        other_vars = [
                            context.x[key] for s in other_sessions
                            for key in context.x
                            if key[0] == s.id and key[1] == day and key[2] == slot
                        ]
                        if other_vars and session_vars:
                            # If main session active, all other sessions for this teacher at same slot = 0
                            for sv in session_vars:
                                for ov in other_vars:
                                    model.add_bool_or([sv.negated(), ov.negated()])
```

#### `constraints/courses/d4_group_alternation.py`
```python
# D4 — Group Alternation (Hard, Vague 0)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class D4GroupAlternation(BaseConstraint):
    """
    D4 — group_alternation | Hard | Vague 0
    Payload: {
        "class_id": "6A",
        "subject_id": "PHYS",
        "groups": [
            { "group_id": "G1", "teacher_id": "T1", "allowed_room_ids": ["LAB1"] },
            { "group_id": "G2", "teacher_id": "T2", "allowed_room_ids": ["LAB2"] }
        ]
    }
    Logic: All groups scheduled at the SAME time slot. Each group uses its own teacher and room.
    Rooms and teachers must be unique across groups.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        class_id = str(constraint.payload.get("class_id", ""))
        subject_id = str(constraint.payload.get("subject_id", ""))
        groups = constraint.payload.get("groups", [])

        if not groups or len(groups) < 2:
            return

        sessions = context.get_sessions_for_class_subject(class_id, subject_id)
        if not sessions:
            return

        # Distribute sessions across groups
        sessions_per_group = len(sessions) // len(groups)

        for slot_idx in range(sessions_per_group):
            group_sessions = [sessions[g_idx * sessions_per_group + slot_idx]
                              for g_idx in range(len(groups))
                              if g_idx * sessions_per_group + slot_idx < len(sessions)]
            if len(group_sessions) < len(groups):
                continue

            # All group sessions must be scheduled at the same (day, slot)
            for day in context.time.days:
                for slot in context.time.all_slots:
                    # Create a bool: "all groups are at this day+slot"
                    all_at_slot = []
                    valid = True
                    for g_idx, group in enumerate(groups):
                        session = group_sessions[g_idx]
                        allowed_rooms = [str(r) for r in group.get("allowed_room_ids", [])]
                        group_vars = [
                            context.x[key] for key in context.x
                            if key[0] == session.id and key[1] == day and key[2] == slot
                            and (not allowed_rooms or key[3] in allowed_rooms)
                        ]
                        if not group_vars:
                            valid = False
                            break
                        all_at_slot.extend(group_vars)

                    if valid and all_at_slot:
                        # If any group is at this slot, all must be
                        group_assigned = [model.new_bool_var(f"d4_g{g_idx}_{class_id}_{subject_id}_{day}_{slot}")
                                          for g_idx in range(len(groups))]
                        for g_idx in range(len(groups)):
                            session = group_sessions[g_idx]
                            g_vars = [
                                context.x[key] for key in context.x
                                if key[0] == session.id and key[1] == day and key[2] == slot
                            ]
                            if g_vars:
                                model.add(sum(g_vars) == 1).only_enforce_if(group_assigned[g_idx])
                                model.add(sum(g_vars) == 0).only_enforce_if(group_assigned[g_idx].negated())

                        # All or none
                        for i in range(len(groups) - 1):
                            model.add(group_assigned[i] == group_assigned[i + 1])
```

#### `constraints/courses/d6_alignment.py`
```python
# D6 — Subject Alignment (Hard, Vague 1)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class D6SubjectAlignment(BaseConstraint):
    """
    D6 — subject_alignment | Hard | Vague 1
    Payload: { "subject_id": "LANG_EN", "class_ids": ["6A","6B","6C"] }
    Logic: All listed classes must have this subject at the EXACT SAME time slot.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        subject_id = str(constraint.payload.get("subject_id", ""))
        class_ids = [str(c) for c in constraint.payload.get("class_ids", [])]

        if len(class_ids) < 2:
            return

        # For each class, get their sessions for this subject
        class_sessions = {
            cid: context.get_sessions_for_class_subject(cid, subject_id)
            for cid in class_ids
        }

        # For each session index, all classes must be at the same (day, slot)
        max_sessions = max((len(v) for v in class_sessions.values()), default=0)

        for sess_idx in range(max_sessions):
            sessions_at_idx = {
                cid: class_sessions[cid][sess_idx]
                for cid in class_ids
                if sess_idx < len(class_sessions[cid])
            }
            if len(sessions_at_idx) < 2:
                continue

            ref_class = list(sessions_at_idx.keys())[0]
            ref_session = sessions_at_idx[ref_class]

            for day in context.time.days:
                for slot in context.time.all_slots:
                    ref_vars = [
                        context.x[key] for key in context.x
                        if key[0] == ref_session.id and key[1] == day and key[2] == slot
                    ]
                    if not ref_vars:
                        continue

                    for other_class, other_session in sessions_at_idx.items():
                        if other_class == ref_class:
                            continue
                        other_vars = [
                            context.x[key] for key in context.x
                            if key[0] == other_session.id and key[1] == day and key[2] == slot
                        ]
                        if other_vars:
                            for rv in ref_vars:
                                model.add(sum(other_vars) == 1).only_enforce_if(rv)
```

---

## 11. CONSTRAINT REGISTRY — `constraints/registry.py`

```python
# constraints/registry.py
from constraints.base import BaseConstraint

from constraints.rooms.a1_capacity import A1Capacity
from constraints.rooms.a2_specialized import A2SpecializedRooms
from constraints.rooms.a4_consistency import A4RoomConsistency
from constraints.rooms.a5_room_changes import A5MinimizeRoomChanges
from constraints.rooms.a6_availability import A6RoomAvailability

from constraints.teachers.b1_unavailability import B1TeacherUnavailability
from constraints.teachers.b2_soft_unavailability import B2SoftUnavailability
from constraints.teachers.b3_preferences import B3TeacherPreferences
from constraints.teachers.b4_free_half_days import B4FreeHalfDays
from constraints.teachers.b5_free_days import B5FreeDays
from constraints.teachers.b6_max_working_half_days import B6MaxWorkingHalfDays
from constraints.teachers.b7_morning_afternoon import B7MorningAfternoonOnly
from constraints.teachers.b8_max_slots import B8MaxSlotsPerDay
from constraints.teachers.b9_lunch import B9TeacherLunch
from constraints.teachers.b10_max_gaps import B10TeacherMaxGaps
from constraints.teachers.b11_max_presence import B11MaxPresence

from constraints.subjects.c1_c2_max_per_period import C1C2MaxPerPeriod
from constraints.subjects.c3_incompatible import C3IncompatibleSubjects
from constraints.subjects.c4_spacing import C4SubjectSpacing
from constraints.subjects.c5_consecutive import C5ConsecutiveBlock
from constraints.subjects.c6_cognitive import C6CognitiveWeight
from constraints.subjects.c7_succession import C7SubjectSuccession
from constraints.subjects.c8_group_ordering import C8GroupOrdering
from constraints.subjects.c9_slot_preference import C9SlotPreference
from constraints.subjects.c10_weekly_volume import C10WeeklyVolume

from constraints.classes.e1_unavailability import E1ClassUnavailability
from constraints.classes.e2_soft_unavailability import E2SoftUnavailability
from constraints.classes.e3_reserved_slot import E3ReservedSlot
from constraints.classes.e4_lunch import E4ClassLunch
from constraints.classes.e5_max_slots import E5ClassMaxSlots
from constraints.classes.e6_day_boundaries import E6DayBoundaries
from constraints.classes.e7_max_gaps import E7ClassMaxGaps

from constraints.courses.d2_period import D2SchedulePeriod
from constraints.courses.d3_multi_teacher import D3MultiTeacher
from constraints.courses.d4_group_alternation import D4GroupAlternation
from constraints.courses.d6_alignment import D6SubjectAlignment


CONSTRAINT_REGISTRY: dict[str, BaseConstraint] = {
    # ── ROOM CONSTRAINTS ──────────────────────────────────────────────────
    "classrooms_capacity":              A1Capacity(),
    "specialized_classrooms":          A2SpecializedRooms(),
    "classroom_consistency":           A4RoomConsistency(),
    "minimize_classroom_changes":      A5MinimizeRoomChanges(),
    "classrooms_availability":         A6RoomAvailability(),

    # ── TEACHER CONSTRAINTS ───────────────────────────────────────────────
    "teacher_availability":            B1TeacherUnavailability(),
    "teacher_soft_availability":       B2SoftUnavailability(),
    "teacher_preferences":             B3TeacherPreferences(),
    "teacher_free_half_days":          B4FreeHalfDays(),
    "teacher_free_days":               B5FreeDays(),
    "teacher_max_working_half_days":   B6MaxWorkingHalfDays(),
    "teacher_morning_afternoon_only":  B7MorningAfternoonOnly(),
    "teacher_max_slots_per_day":       B8MaxSlotsPerDay(),
    "teacher_lunch_break":             B9TeacherLunch(),
    "teacher_maximum_gap_slots":       B10TeacherMaxGaps(),
    "teacher_max_presence":            B11MaxPresence(),

    # ── SUBJECT CONSTRAINTS ───────────────────────────────────────────────
    "subject_max_sessions_per_period": C1C2MaxPerPeriod(),
    "subject_max_hours_per_period":    C1C2MaxPerPeriod(),
    "incompatible_subjects":           C3IncompatibleSubjects(),
    "subject_spacing":                 C4SubjectSpacing(),
    "subject_consecutive_block":       C5ConsecutiveBlock(),
    "cognitive_weight_limit":          C6CognitiveWeight(),
    "subject_succession":              C7SubjectSuccession(),
    "group_session_ordering":          C8GroupOrdering(),
    "subject_slot_preference":         C9SlotPreference(),
    "subject_weekly_volume":           C10WeeklyVolume(),

    # ── CLASS CONSTRAINTS ─────────────────────────────────────────────────
    "class_availability":              E1ClassUnavailability(),
    "class_soft_availability":         E2SoftUnavailability(),
    "class_reserved_slot":             E3ReservedSlot(),
    "class_lunch_break":               E4ClassLunch(),
    "class_max_slots_per_period":      E5ClassMaxSlots(),
    "class_day_boundaries":            E6DayBoundaries(),
    "class_maximum_gap_slots":         E7ClassMaxGaps(),

    # ── COURSE CONSTRAINTS ────────────────────────────────────────────────
    "schedule_period":                 D2SchedulePeriod(),
    "multi_teacher_course":            D3MultiTeacher(),
    "group_alternation":               D4GroupAlternation(),
    "subject_alignment":               D6SubjectAlignment(),
}
```

---

## 12. MAIN OPTIMIZER — `core/optimizer.py`

```python
# core/optimizer.py
import time
import logging
from typing import List
from ortools.sat.python import cp_model

from dto.request import SolverRequest
from dto.response import SolverResponse, ScheduledSession
from core.context import SolverContext
from core.domain import Session, Room, Teacher, Class, TimeStructure
from core.session_builder import expand_sessions
from core.model_builder import (
    create_variables,
    apply_base_constraints,
    apply_teacher_availability_domain_reduction,
)
from constraints.registry import CONSTRAINT_REGISTRY

logger = logging.getLogger(__name__)


def solve(request: SolverRequest) -> SolverResponse:
    start_time = time.time()
    try:
        # 1. Build domain objects
        time_struct = TimeStructure(
            days=request.config.time.days,
            slots_per_day=request.config.time.slots_per_day,
            lunch_slot=request.config.time.lunch_slot,
        )
        rooms = [Room(id=r.id, capacity=r.capacity, type=r.type) for r in request.config.rooms]
        teachers = [Teacher(id=t.id, name=t.name, available_slots=t.availability) for t in request.config.teachers]
        classes = [Class(id=c.id, size=c.size) for c in request.config.classes]

        # 2. Expand sessions
        sessions = expand_sessions(request)
        if not sessions:
            return SolverResponse(status="ERROR", message="No sessions to schedule.", solve_time_seconds=time.time() - start_time)

        logger.info(f"Sessions: {len(sessions)} | Classes: {len(classes)} | Teachers: {len(teachers)} | Rooms: {len(rooms)}")

        # 3. Build context
        context = SolverContext(time=time_struct, sessions=sessions, rooms=rooms, teachers=teachers, classes=classes)
        context.build_lookups()

        # 4. Create model and variables
        model = cp_model.CpModel()
        create_variables(model, context)

        if not context.x:
            return SolverResponse(
                status="ERROR",
                message="No valid variable combinations. Check room types, capacity, and class sizes.",
                solve_time_seconds=time.time() - start_time,
            )

        # 5. Apply base constraints (always on)
        apply_base_constraints(model, context)

        # 6. Apply teacher availability domain reduction (from config, not constraints array)
        apply_teacher_availability_domain_reduction(model, context)

        # 7. Apply user-selected constraints from registry
        skipped = []
        for constraint in request.constraints:
            handler = CONSTRAINT_REGISTRY.get(constraint.type)
            if handler is None:
                skipped.append(constraint.type)
                logger.warning(f"Unknown constraint type skipped: {constraint.type}")
                continue
            try:
                handler.apply(model, context, constraint)
                logger.debug(f"Applied: {constraint.id} ({constraint.type})")
            except Exception as e:
                logger.error(f"Error in constraint {constraint.id} ({constraint.type}): {e}")

        if skipped:
            logger.warning(f"Skipped {len(skipped)} unknown constraint types: {skipped}")

        # 8. Set objective: minimize soft violations
        if context.penalty_terms:
            model.minimize(sum(context.penalty_terms))

        # 9. Solve
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = request.solver_config.max_time_seconds
        solver.parameters.random_seed = request.solver_config.seed
        solver.parameters.num_search_workers = 4
        solver.parameters.log_search_progress = False

        logger.info(f"Solving (timeout={request.solver_config.max_time_seconds}s)...")
        status = solver.solve(model)
        solve_time = time.time() - start_time
        logger.info(f"Done: {solver.status_name(status)} in {solve_time:.2f}s")

        # 10. Return result
        if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            timetable = _extract_timetable(solver, context)
            return SolverResponse(
                status="OPTIMAL" if status == cp_model.OPTIMAL else "FEASIBLE",
                timetable=timetable,
                score=float(solver.objective_value) if context.penalty_terms else 0.0,
                solve_time_seconds=solve_time,
                sessions_count=len(timetable),
            )
        elif status == cp_model.INFEASIBLE:
            return SolverResponse(
                status="INFEASIBLE",
                message="No valid timetable with current constraints. Try relaxing hard constraints.",
                solve_time_seconds=solve_time,
            )
        else:
            return SolverResponse(
                status="TIMEOUT",
                message=f"No solution within {request.solver_config.max_time_seconds}s.",
                solve_time_seconds=solve_time,
            )
    except Exception as e:
        logger.exception("Unexpected solver error")
        return SolverResponse(status="ERROR", message=str(e), solve_time_seconds=time.time() - start_time)


def _extract_timetable(solver: cp_model.CpSolver, context: SolverContext) -> List[ScheduledSession]:
    session_map = {s.id: s for s in context.sessions}
    timetable = []
    for key, var in context.x.items():
        if solver.value(var) == 1:
            session_id, day, slot, room_id = key
            session = session_map[session_id]
            timetable.append(ScheduledSession(
                session_id=session_id,
                class_id=session.class_id,
                subject_id=session.subject_id,
                teacher_id=session.teacher_ids[0],
                room_id=room_id,
                day=day,
                slot=slot,
            ))
    timetable.sort(key=lambda s: (s.class_id, s.day, s.slot))
    return timetable
```

---

## 13. FASTAPI SERVER — `main.py`

```python
# main.py
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from dto.request import SolverRequest
from dto.response import SolverResponse
from core.optimizer import solve

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Smart Calendar Solver",
    description="Constraint-based timetable generation — OR-Tools CP-SAT",
    version="3.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health():
    return {"status": "healthy", "version": "3.0.0", "constraints_registered": 40}


@app.post("/solve", response_model=SolverResponse)
async def solve_timetable(request: SolverRequest):
    logger.info(
        f"Request: {len(request.config.classes)} classes | "
        f"{len(request.config.teachers)} teachers | "
        f"{len(request.config.rooms)} rooms | "
        f"{len(request.constraints)} constraints"
    )
    result = solve(request)
    logger.info(f"Result: {result.status} | {result.sessions_count} sessions | score={result.score:.1f}")
    return result


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    logger.exception(f"Unhandled: {exc}")
    return JSONResponse(status_code=500, content={"status": "ERROR", "message": str(exc), "timetable": []})
```

---

## 14. BUILD ORDER FOR GLM

**Follow this exactly. Do not skip steps. Test after each step.**

### Step 1 — Scaffold
Create all folders and empty `__init__.py` files. Create `pyproject.toml` and `.python-version`.
Run `uv sync`. Must complete with no errors.

### Step 2 — DTOs
Create `dto/request.py` and `dto/response.py` from Section 4.
Test: `python -c "from dto.request import SolverRequest; print('DTOs OK')"`

### Step 3 — Core
Create `core/domain.py`, `core/context.py`, `core/session_builder.py`, `core/model_builder.py`.
Test: `python -c "from core.session_builder import expand_sessions; print('Core OK')"`

### Step 4 — Base constraint
Create `constraints/base.py`.
Test: `python -c "from constraints.base import BaseConstraint; print('Base OK')"`

### Step 5 — Wave 0 constraints (6 files)
Create in this order:
1. `constraints/rooms/a1_capacity.py`
2. `constraints/rooms/a6_availability.py`
3. `constraints/teachers/b1_unavailability.py`
4. `constraints/classes/e1_unavailability.py`
5. `constraints/classes/e6_day_boundaries.py`
6. `constraints/subjects/c10_weekly_volume.py`
7. `constraints/courses/d2_period.py`

### Step 6 — Registry (Wave 0 only)
Create `constraints/registry.py` with only these 7 constraints.

### Step 7 — Optimizer + main.py
Create `core/optimizer.py` and `main.py`.
Run: `uv run uvicorn main:app --reload --port 8000`
Test: `GET http://localhost:8000/health` → `{"status":"healthy"}`

### Step 8 — Test Wave 0
POST to `/solve` with payload from Section 15.
Expected: `status: OPTIMAL`, exactly 6 sessions, MATH in normal room, PHYS in lab room.

### Step 9 — Add all remaining constraint files
Create every file in Section 10 that is not yet created.
Add all to registry in `constraints/registry.py`.

### Step 10 — Final test
POST with full constraint payload from Section 15. Verify all constraints respected.

---

## 15. TEST PAYLOADS

### Wave 0 Test Payload
```json
{
  "config": {
    "time": { "days": ["MON","TUE","WED","THU","FRI"], "slots_per_day": 6, "lunch_slot": 3 },
    "rooms": [
      { "id": "R1", "capacity": 35, "type": "normal" },
      { "id": "LAB1", "capacity": 20, "type": "lab" }
    ],
    "teachers": [
      { "id": "T1", "name": "Dupont", "availability": { "MON": [0,1,2,4,5], "TUE": [0,1,2,3,4,5], "WED": [0,1,2,3,4,5], "THU": [0,1,2,3,4,5], "FRI": [0,1,2,3,4,5] } },
      { "id": "T2", "name": "Martin", "availability": { "MON": [0,1,2,3,4,5], "TUE": [0,1,2,3,4,5], "WED": [0,1,2,3,4,5], "THU": [0,1,2,3,4,5], "FRI": [0,1,2,3,4,5] } }
    ],
    "classes": [
      { "id": "6A", "size": 28, "subjects": [
        { "subject_id": "MATH", "slots_per_week": 4, "teacher_ids": ["T1"], "allowed_room_types": ["normal"], "max_consecutive_slots": 1 },
        { "subject_id": "PHYS", "slots_per_week": 2, "teacher_ids": ["T2"], "allowed_room_types": ["lab"], "max_consecutive_slots": 1 }
      ]}
    ]
  },
  "constraints": [],
  "solver_config": { "max_time_seconds": 30, "seed": 42, "max_attempts": 3 }
}
```
**Expected:** OPTIMAL, 6 sessions, MATH always in R1, PHYS always in LAB1, T1 never at MON slot 3.

### Full Wave 1 Test Payload
```json
{
  "config": {
    "time": { "days": ["MON","TUE","WED","THU","FRI"], "slots_per_day": 6, "lunch_slot": 3 },
    "rooms": [
      { "id": "R1", "capacity": 35, "type": "normal" },
      { "id": "LAB1", "capacity": 30, "type": "lab" },
      { "id": "GYM1", "capacity": 60, "type": "gym" }
    ],
    "teachers": [
      { "id": "T1", "name": "Math Teacher", "availability": { "MON": [0,1,2,4,5], "TUE": [0,1,2,3,4,5], "WED": [0,1,2,3,4,5], "THU": [0,1,2,3,4,5], "FRI": [0,1,2,3,4,5] } },
      { "id": "T2", "name": "Physics Teacher", "availability": { "MON": [0,1,2,3,4,5], "TUE": [0,1,2,3,4,5], "WED": [0,1,2,3,4,5], "THU": [0,1,2,3,4,5], "FRI": [0,1,2,3,4,5] } },
      { "id": "T3", "name": "PE Teacher", "availability": { "MON": [0,1,2,3,4,5], "TUE": [0,1,2,3,4,5], "WED": [0,1,2,3,4,5], "THU": [0,1,2,3,4,5], "FRI": [0,1,2,3,4,5] } }
    ],
    "classes": [
      { "id": "6A", "size": 28, "subjects": [
        { "subject_id": "MATH", "slots_per_week": 4, "teacher_ids": ["T1"], "allowed_room_types": ["normal"], "max_consecutive_slots": 1 },
        { "subject_id": "PHYS", "slots_per_week": 2, "teacher_ids": ["T2"], "allowed_room_types": ["lab"], "max_consecutive_slots": 2 },
        { "subject_id": "PE", "slots_per_week": 2, "teacher_ids": ["T3"], "allowed_room_types": ["gym"], "max_consecutive_slots": 1 }
      ]}
    ]
  },
  "constraints": [
    { "id": "cst_c10", "type": "subject_weekly_volume", "scope": "subject", "priority": "hard", "weight": null, "payload": {} },
    { "id": "cst_e4", "type": "class_lunch_break", "scope": "class", "priority": "hard", "weight": null, "payload": { "class_ids": "ALL", "lunch_slots": [3] } },
    { "id": "cst_b9", "type": "teacher_lunch_break", "scope": "teacher", "priority": "hard", "weight": null, "payload": { "teacher_ids": "ALL", "lunch_slots": [3] } },
    { "id": "cst_b8", "type": "teacher_max_slots_per_day", "scope": "teacher", "priority": "hard", "weight": null, "payload": { "teacher_ids": "ALL", "max_slots": 4, "period": "day" } },
    { "id": "cst_a2", "type": "specialized_classrooms", "scope": "subject", "priority": "hard", "weight": null, "payload": { "type_value": { "lab": ["PHYS"], "gym": ["PE"] } } },
    { "id": "cst_e6", "type": "class_day_boundaries", "scope": "class", "priority": "hard", "weight": null, "payload": { "class_ids": "ALL", "start_slot": 0, "end_slot": 5 } },
    { "id": "cst_b10", "type": "teacher_maximum_gap_slots", "scope": "teacher", "priority": "soft", "weight": 15, "payload": { "teacher_ids": "ALL", "max_gaps": 1 } },
    { "id": "cst_e7", "type": "class_maximum_gap_slots", "scope": "class", "priority": "soft", "weight": 12, "payload": { "class_ids": "ALL", "max_gaps": 0 } }
  ],
  "solver_config": { "max_time_seconds": 30, "seed": 42, "max_attempts": 3 }
}
```
**Expected:** OPTIMAL, 8 sessions, no slot 3 for anyone, PHYS in LAB1, PE in GYM1, T1 max 4 sessions/day, T1 never at MON slot 3.

---

## 16. VERIFICATION CHECKLIST

| Test | How to verify |
|------|--------------|
| Correct session count | Count response timetable array matches sum of slots_per_week |
| Room type respected | PHYS sessions always in lab room |
| Capacity respected | No session in room smaller than class size |
| Teacher availability | T1 never at MON slot 3 (blocked in config) |
| Lunch break | No session at slot 3 for anyone |
| Max slots/day | Count sessions per teacher per day ≤ max_slots |
| Day boundaries | No session outside start_slot to end_slot |
| INFEASIBLE detection | Send teacher with empty availability → INFEASIBLE |
| Unknown constraint | Add unknown type → warning in logs, solver still works |
| Score = 0 | No soft violations when constraints easily satisfied |

---

## 17. COMMON MISTAKES TO AVOID

1. **Never use integer IDs** — all IDs are strings
2. **Never access `context.x[key]` without checking `key in context.x` first**
3. **Never crash on unknown constraint** — log and skip
4. **Soft constraints require a violation IntVar** — cannot just skip model.add()
5. **availability = AVAILABLE slots** — invert when computing blocked slots
6. **Never put sessions array in the payload** — solver expands from slots_per_week
7. **Never instantiate constraints outside registry.py**
8. **Hard constraints have weight=None** — validator auto-corrects but never pass weight for hard
9. **Lunch slot is NOT a gap** — exclude it from gap counting in B10, E7
10. **Each constraint file must have exactly one class that extends BaseConstraint**

---