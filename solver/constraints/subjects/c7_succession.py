# C7 — Subject Succession (Both, Vague 2)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class C7SubjectSuccession(BaseConstraint):
    """
    C7 — subject_succession | Hard or Soft | Vague 2
    Payload: { "subject_pairs": [{ "first": "HIST", "then": "GEO" }] }
    Logic: "first" subject must be immediately followed by "then" subject (consecutive slots, same day).
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        pairs = constraint.payload.get("subject_pairs", [])
        for class_obj in context.classes:
            for pair in pairs:
                first_id = str(pair.get("first", ""))
                then_id = str(pair.get("then", ""))
                first_sessions = context.get_sessions_for_class_subject(class_obj.id, first_id)
                then_sessions = context.get_sessions_for_class_subject(class_obj.id, then_id)
                if not first_sessions or not then_sessions:
                    continue

                for day in context.time.days:
                    for slot in context.time.all_slots[:-1]:
                        next_slot = slot + 1
                        if slot == context.time.lunch_slot or next_slot == context.time.lunch_slot:
                            continue
                        first_at_slot = [
                            context.x[key] for s in first_sessions
                            for key in context.x
                            if key[0] == s.id and key[1] == day and key[2] == slot
                        ]
                        then_at_next = [
                            context.x[key] for s in then_sessions
                            for key in context.x
                            if key[0] == s.id and key[1] == day and key[2] == next_slot
                        ]
                        if first_at_slot and then_at_next:
                            pair_active = model.new_bool_var(f"c7_{class_obj.id}_{first_id}_{then_id}_{day}_{slot}")
                            model.add_bool_and(first_at_slot + then_at_next).only_enforce_if(pair_active)