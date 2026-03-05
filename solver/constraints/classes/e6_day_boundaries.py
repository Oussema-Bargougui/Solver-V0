# E6 — Class Day Boundaries (Hard, Vague 0)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint


class E6DayBoundaries(BaseConstraint):
    """
    E6 — class_day_boundaries | Hard | Vague 0
    Payload: { "class_ids": "ALL", "start_slot": 0, "end_slot": 5 }
    Logic: No session can be placed outside [start_slot, end_slot] for these classes.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        class_ids = self.resolve_ids(
            constraint.payload.get("class_ids"),
            [c.id for c in context.classes]
        )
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