# E2 — Class Soft Unavailability (Soft, Vague 2)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint


class E2SoftUnavailability(BaseConstraint):
    """
    E2 — class_soft_availability | Soft | Vague 2
    Payload: { "class_id": "6A", "preferred_off_slots": { "FRI": [5] } }
    Logic: Penalize if class is scheduled at preferred-off slots.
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