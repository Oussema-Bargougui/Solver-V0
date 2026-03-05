# E5 — Class Max Slots Per Period (Both, Vague 1)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint


class E5ClassMaxSlots(BaseConstraint):
    """
    E5 — class_max_slots_per_period | Hard or Soft | Vague 1
    Payload: { "class_ids": "ALL", "max_slots": 7, "period": "day" }
    period: "day" = full day cap, "half_day" = cap each half separately
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        class_ids = self.resolve_ids(
            constraint.payload.get("class_ids"),
            [c.id for c in context.classes]
        )
        max_slots = constraint.payload.get("max_slots", 7)
        period = constraint.payload.get("period", "day")

        for class_id in class_ids:
            sessions = context.sessions_by_class.get(class_id, [])
            if not sessions:
                continue
            for day in context.time.days:
                groups = (
                    [context.time.morning_slots, context.time.afternoon_slots]
                    if period == "half_day"
                    else [context.time.all_slots]
                )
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
                            f"e5_{class_id}_{day}"
                        )