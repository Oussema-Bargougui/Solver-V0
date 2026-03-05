# E1 — Class Unavailability (Hard, Vague 0)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint


class E1ClassUnavailability(BaseConstraint):
    """
    E1 — class_availability | Hard | Vague 0
    Payload: { "class_id": "6A", "unavailable_slots": { "WED": [3,4,5] } }
    Logic: Block specific day+slot combinations for a class.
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