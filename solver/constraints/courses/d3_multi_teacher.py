# D3 — Co-Teaching (Hard, Vague 1)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint


class D3MultiTeacher(BaseConstraint):
    """
    D3 — multi_teacher_course | Hard | Vague 1
    Payload: { "sessions": [{ "session_id": "6A_PHYS_LAB_1", "teacher_ids": ["T1","T3"] }] }
    Logic: All listed teachers must be free at the slot where this session is placed.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        session_rules = constraint.payload.get("sessions", [])
        for rule in session_rules:
            session_id = str(rule.get("session_id", ""))
            teacher_ids = [str(t) for t in rule.get("teacher_ids", [])]
            if not session_id or not teacher_ids:
                continue

            for day in context.time.days:
                for slot in context.time.all_slots:
                    session_vars = [
                        context.x[key] for key in context.x
                        if key[0] == session_id and key[1] == day and key[2] == slot
                    ]
                    if not session_vars:
                        continue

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
                        for sv in session_vars:
                            for ov in other_vars:
                                model.add_bool_or([sv.negated(), ov.negated()])