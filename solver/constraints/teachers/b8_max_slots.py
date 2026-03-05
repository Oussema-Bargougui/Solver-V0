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