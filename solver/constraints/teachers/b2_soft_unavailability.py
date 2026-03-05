# B2 — Soft Teacher Unavailability (Soft, Vague 2)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class B2SoftUnavailability(BaseConstraint):
    """
    B2 — teacher_soft_availability | Soft | Vague 2
    Payload: { "teacher_id": "T3", "preferred_off_slots": { "MON": [0], "FRI": [4,5] } }
    Logic: Penalize if teacher is assigned at preferred-off slots.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        teacher_id = str(constraint.payload.get("teacher_id", ""))
        preferred_off = constraint.payload.get("preferred_off_slots", {})
        if not teacher_id or teacher_id not in context.teacher_by_id:
            return
        for day, slots in preferred_off.items():
            for slot in slots:
                vars_ = context.get_vars_for_teacher_day_slot(teacher_id, day, slot)
                for var in vars_:
                    context.penalty_terms.append(constraint.weight * var)