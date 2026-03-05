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