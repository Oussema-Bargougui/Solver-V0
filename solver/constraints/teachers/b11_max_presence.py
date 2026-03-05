# B11 — Teacher Max Presence (Both, Vague 2)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class B11MaxPresence(BaseConstraint):
    """
    B11 — teacher_max_presence | Hard or Soft | Vague 2
    Payload: { "teacher_ids": "ALL", "max_presence_slots": 6 }
    Presence = span from first to last session (last_slot - first_slot + 1).
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        teacher_ids = self.resolve_ids(constraint.payload.get("teacher_ids"), [t.id for t in context.teachers])
        max_presence = constraint.payload.get("max_presence_slots", 6)
        lunch = context.time.lunch_slot

        for teacher_id in teacher_ids:
            sessions = context.sessions_by_teacher.get(teacher_id, [])
            if not sessions:
                continue
            for day in context.time.days:
                usable = [s for s in context.time.all_slots if s != lunch]
                slot_has_session = {}
                for slot in usable:
                    vars_ = context.get_vars_for_teacher_day_slot(teacher_id, day, slot)
                    if vars_:
                        has = model.new_bool_var(f"b11_has_{teacher_id}_{day}_{slot}")
                        model.add(sum(vars_) >= 1).only_enforce_if(has)
                        model.add(sum(vars_) == 0).only_enforce_if(has.negated())
                        slot_has_session[slot] = has

                if not slot_has_session:
                    continue

                slots_list = sorted(slot_has_session.keys())
                span = model.new_int_var(0, context.time.slots_per_day, f"b11_span_{teacher_id}_{day}")
                for s1 in slots_list:
                    for s2 in slots_list:
                        if s2 <= s1:
                            continue
                        both = model.new_bool_var(f"b11_both_{teacher_id}_{day}_{s1}_{s2}")
                        model.add_bool_and([slot_has_session[s1], slot_has_session[s2]]).only_enforce_if(both)
                        model.add(span >= s2 - s1 + 1).only_enforce_if(both)

                if constraint.priority == "hard":
                    model.add(span <= max_presence)
                else:
                    self.add_soft_penalty(
                        model, context,
                        span - max_presence,
                        constraint.weight, context.time.slots_per_day,
                        f"b11_{teacher_id}_{day}"
                    )