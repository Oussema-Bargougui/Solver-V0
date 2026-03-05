# C3 — Incompatible Subjects (Both, Vague 2)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class C3IncompatibleSubjects(BaseConstraint):
    """
    C3 — incompatible_subjects | Hard or Soft | Vague 2
    Payload: { "subject_pairs": [["MATH","PHYS"],["HIST","GEO"]], "period": "half_day" }
    Logic: These subject pairs cannot both appear in the same period for the same class.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        pairs = constraint.payload.get("subject_pairs", [])
        period = constraint.payload.get("period", "half_day")

        for class_obj in context.classes:
            for pair in pairs:
                if len(pair) != 2:
                    continue
                s1_id, s2_id = str(pair[0]), str(pair[1])
                sessions1 = context.get_sessions_for_class_subject(class_obj.id, s1_id)
                sessions2 = context.get_sessions_for_class_subject(class_obj.id, s2_id)
                if not sessions1 or not sessions2:
                    continue

                for day in context.time.days:
                    slot_groups = (
                        [context.time.morning_slots, context.time.afternoon_slots]
                        if period == "half_day" else [context.time.all_slots]
                    )
                    for slot_group in slot_groups:
                        vars1 = [
                            context.x[key] for sess in sessions1
                            for key in context.x
                            if key[0] == sess.id and key[1] == day and key[2] in slot_group
                        ]
                        vars2 = [
                            context.x[key] for sess in sessions2
                            for key in context.x
                            if key[0] == sess.id and key[1] == day and key[2] in slot_group
                        ]
                        if not vars1 or not vars2:
                            continue
                        if constraint.priority == "hard":
                            # At most one of the two subjects in this period
                            model.add(sum(vars1) + sum(vars2) <= 1)
                        else:
                            conflict = model.new_bool_var(f"c3_{class_obj.id}_{s1_id}_{s2_id}_{day}_{slot_group[0]}")
                            model.add(sum(vars1) + sum(vars2) >= 2).only_enforce_if(conflict)
                            model.add(sum(vars1) + sum(vars2) <= 1).only_enforce_if(conflict.negated())
                            context.penalty_terms.append(constraint.weight * conflict)