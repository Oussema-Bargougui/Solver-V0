# C4 — Subject Spacing (Both, Vague 2)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class C4SubjectSpacing(BaseConstraint):
    """
    C4 — subject_spacing | Hard or Soft | Vague 2
    Payload: { "subject_ids": ["MATH"], "min_half_days_between": 2 }
    Logic: Sessions of this subject must be separated by at least N half-days.
    Uses global half-day index: day_index * 2 + (0 if morning else 1)
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        subject_ids = self.resolve_ids(
            constraint.payload.get("subject_ids"),
            list(context.sessions_by_subject.keys())
        )
        min_gap = constraint.payload.get("min_half_days_between", 2)

        for class_obj in context.classes:
            for subject_id in subject_ids:
                sessions = context.get_sessions_for_class_subject(class_obj.id, subject_id)
                if len(sessions) < 2:
                    continue

                # For each session, compute its half-day index variable
                session_hd: dict = {}
                for session in sessions:
                    hd_var = model.new_int_var(
                        0, len(context.time.days) * 2 - 1,
                        f"c4_hd_{session.id}"
                    )
                    # hd_var = day_index * 2 + half (0=morning, 1=afternoon)
                    for day_idx, day in enumerate(context.time.days):
                        for slot in context.time.all_slots:
                            vars_ = [
                                context.x[key] for key in context.x
                                if key[0] == session.id and key[1] == day and key[2] == slot
                            ]
                            if vars_:
                                half = 0 if slot < context.time.lunch_slot else 1
                                hd_value = day_idx * 2 + half
                                for var in vars_:
                                    model.add(hd_var == hd_value).only_enforce_if(var)
                    session_hd[session.id] = hd_var

                # Enforce min gap between every pair
                for i, s1 in enumerate(sessions):
                    for s2 in sessions[i+1:]:
                        diff = model.new_int_var(
                            -len(context.time.days) * 2,
                            len(context.time.days) * 2,
                            f"c4_diff_{s1.id}_{s2.id}"
                        )
                        model.add(diff == session_hd[s1.id] - session_hd[s2.id])
                        abs_diff = model.new_int_var(0, len(context.time.days) * 2, f"c4_abs_{s1.id}_{s2.id}")
                        model.add_abs_equality(abs_diff, diff)

                        if constraint.priority == "hard":
                            model.add(abs_diff >= min_gap)
                        else:
                            self.add_soft_penalty(
                                model, context,
                                min_gap - abs_diff,
                                constraint.weight, min_gap,
                                f"c4_{s1.id}_{s2.id}"
                            )