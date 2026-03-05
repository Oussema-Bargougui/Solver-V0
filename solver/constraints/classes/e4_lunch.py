# E4 — Class Lunch Break (Hard, Vague 1)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint


class E4ClassLunch(BaseConstraint):
    """
    E4 — class_lunch_break | Hard | Vague 1
    Payload: { "class_ids": "ALL", "lunch_slots": [3] }
    Logic: No class session at any lunch slot.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        class_ids = self.resolve_ids(
            constraint.payload.get("class_ids"),
            [c.id for c in context.classes]
        )
        lunch_slots = constraint.payload.get("lunch_slots", [context.time.lunch_slot])
        for class_id in class_ids:
            for day in context.time.days:
                for slot in lunch_slots:
                    for session in context.sessions_by_class.get(class_id, []):
                        for key in list(context.x.keys()):
                            if key[0] == session.id and key[1] == day and key[2] == slot:
                                model.add(context.x[key] == 0)