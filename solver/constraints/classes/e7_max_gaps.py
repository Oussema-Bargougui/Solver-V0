# E7 — Class Maximum Gap Slots (Both, Vague 1)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint


class E7ClassMaxGaps(BaseConstraint):
    """
    E7 — class_maximum_gap_slots | Hard or Soft | Vague 1
    Payload: { "class_ids": "ALL", "max_gaps": 0 }
    A gap = slot between first and last session of the day with no session. Lunch excluded.
    0 gaps = perfectly compact schedule.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        class_ids = self.resolve_ids(
            constraint.payload.get("class_ids"),
            [c.id for c in context.classes]
        )
        max_gaps = constraint.payload.get("max_gaps", 0)
        lunch = context.time.lunch_slot

        for class_id in class_ids:
            sessions = context.sessions_by_class.get(class_id, [])
            if not sessions:
                continue
            for day in context.time.days:
                usable = [s for s in context.time.all_slots if s != lunch]
                n = len(usable)
                slot_has: dict = {}
                for slot in usable:
                    vars_ = context.get_vars_for_class_day_slot(class_id, day, slot)
                    if vars_:
                        has = model.new_bool_var(f"e7_has_{class_id}_{day}_{slot}")
                        model.add(sum(vars_) >= 1).only_enforce_if(has)
                        model.add(sum(vars_) == 0).only_enforce_if(has.negated())
                        slot_has[slot] = has

                if len(slot_has) < 2:
                    continue

                slots_list = sorted(slot_has.keys())
                span = model.new_int_var(0, n, f"e7_span_{class_id}_{day}")
                session_count = model.new_int_var(0, n, f"e7_count_{class_id}_{day}")
                model.add(session_count == sum(slot_has.values()))

                for s1 in slots_list:
                    for s2 in slots_list:
                        if s2 <= s1:
                            continue
                        both = model.new_bool_var(f"e7_both_{class_id}_{day}_{s1}_{s2}")
                        model.add_bool_and([slot_has[s1], slot_has[s2]]).only_enforce_if(both)
                        model.add(span >= s2 - s1 + 1).only_enforce_if(both)

                gap_count = model.new_int_var(0, n, f"e7_gaps_{class_id}_{day}")
                model.add(gap_count == span - session_count)

                if constraint.priority == "hard":
                    model.add(gap_count <= max_gaps)
                else:
                    self.add_soft_penalty(
                        model, context,
                        gap_count - max_gaps,
                        constraint.weight, n,
                        f"e7_{class_id}_{day}"
                    )