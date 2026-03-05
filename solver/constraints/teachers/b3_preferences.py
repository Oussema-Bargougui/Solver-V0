# B3 — Teacher Preferences (Soft, Vague 0+)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class B3TeacherPreferences(BaseConstraint):
    """
    B3 — teacher_preferences | Soft | Vague 0+
    Payload: { "teacher_id": "T2", "preferred_slots": { "MON": [0,1,2], "TUE": [0,1,2] } }
    Logic: Penalize if teacher is assigned OUTSIDE preferred slots.
    Inverse of B2: B2 = avoid these, B3 = prefer these.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        teacher_id = str(constraint.payload.get("teacher_id", ""))
        preferred = constraint.payload.get("preferred_slots", {})
        if not teacher_id or teacher_id not in context.teacher_by_id:
            return
        for day in context.time.days:
            preferred_day = preferred.get(day, [])
            for slot in context.time.all_slots:
                if slot not in preferred_day:
                    vars_ = context.get_vars_for_teacher_day_slot(teacher_id, day, slot)
                    for var in vars_:
                        context.penalty_terms.append(constraint.weight * var)