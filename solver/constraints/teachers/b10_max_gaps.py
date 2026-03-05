from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class B10TeacherMaxGaps(BaseConstraint):
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        teacher_ids = self.resolve_ids(constraint.payload.get("teacher_ids"), [t.id for t in context.teachers])
        max_gaps = int(constraint.payload.get("max_gaps", 1))
        lunch = context.time.lunch_slot

        for teacher_id in teacher_ids:
            sessions = context.sessions_by_teacher.get(teacher_id, [])
            if not sessions:
                continue
            for day in context.time.days:
                usable = [s for s in context.time.all_slots if s != lunch]
                n = len(usable)
                if n < 2:
                    continue

                slot_has_session = {}
                for slot in usable:
                    vars_ = context.get_vars_for_teacher_day_slot(teacher_id, day, slot)
                    if vars_:
                        has = model.new_bool_var(f"b10_has_{teacher_id}_{day}_{slot}")
                        model.add(sum(vars_) >= 1).only_enforce_if(has)
                        model.add(sum(vars_) == 0).only_enforce_if(has.negated())
                        slot_has_session[slot] = has

                if len(slot_has_session) < 2:
                    continue

                slots_list = sorted(slot_has_session.keys())

                # session_count_var = number of slots that have a session
                session_count_var = model.new_int_var(0, n, f"b10_sc_{teacher_id}_{day}")
                model.add(session_count_var == sum(slot_has_session[s] for s in slots_list))

                # span = distance from first to last session slot + 1
                span = model.new_int_var(0, n, f"b10_span_{teacher_id}_{day}")
                for i, s1 in enumerate(slots_list):
                    for s2 in slots_list[i+1:]:
                        both = model.new_bool_var(f"b10_both_{teacher_id}_{day}_{s1}_{s2}")
                        model.add_bool_and([slot_has_session[s1], slot_has_session[s2]]).only_enforce_if(both)
                        model.add_bool_or([slot_has_session[s1].negated(), slot_has_session[s2].negated()]).only_enforce_if(both.negated())
                        model.add(span >= s2 - s1 + 1).only_enforce_if(both)

                # gap_count = span - session_count  (number of empty slots inside the block)
                gap_count = model.new_int_var(0, n, f"b10_gaps_{teacher_id}_{day}")
                model.add(gap_count == span - session_count_var)

                if constraint.priority == "hard":
                    model.add(gap_count <= max_gaps)
                else:
                    weight = int(constraint.weight or 1)
                    # excess = max(0, gap_count - max_gaps)
                    # We need two IntVars for add_max_equality — it cannot take expressions
                    gap_minus_max = model.new_int_var(-n, n, f"b10_gmm_{teacher_id}_{day}")
                    model.add(gap_minus_max == gap_count - max_gaps)
                    excess = model.new_int_var(0, n, f"b10_excess_{teacher_id}_{day}")
                    zero_var = model.new_int_var(0, 0, f"b10_zero_{teacher_id}_{day}")
                    model.add_max_equality(excess, [gap_minus_max, zero_var])
                    context.penalty_terms.append(weight * excess)