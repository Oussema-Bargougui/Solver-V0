# C9 — Subject Slot Preference (Both, Vague 2)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class C9SlotPreference(BaseConstraint):
    """
    C9 — subject_slot_preference | Hard or Soft | Vague 2
    Payload: { "subject_id": "PE", "mode": "prefer", "slots": { "MON": [4,5], "WED": [4,5] } }
    mode: "block" = forbid sessions at these slots
          "prefer" = penalize sessions NOT at these slots
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        subject_id = str(constraint.payload.get("subject_id", ""))
        mode = constraint.payload.get("mode", "prefer")
        slots_map = constraint.payload.get("slots", {})

        sessions = context.sessions_by_subject.get(subject_id, [])
        if not sessions:
            return

        for day in context.time.days:
            target_slots = slots_map.get(day, [])
            for slot in context.time.all_slots:
                vars_ = [
                    context.x[key] for session in sessions
                    for key in context.x
                    if key[0] == session.id and key[1] == day and key[2] == slot
                ]
                if not vars_:
                    continue

                if mode == "block" and slot in target_slots:
                    for var in vars_:
                        model.add(var == 0)
                elif mode == "prefer" and slot not in target_slots:
                    for var in vars_:
                        context.penalty_terms.append(constraint.weight * var)