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