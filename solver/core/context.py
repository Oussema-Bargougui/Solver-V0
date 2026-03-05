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