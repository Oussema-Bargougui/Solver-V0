# C1/C2 — Subject Max Sessions Per Period (Both, Vague 1)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class C1C2MaxPerPeriod(BaseConstraint):
    """
    C1/C2 — subject_max_sessions_per_period | Hard or Soft | Vague 1
    Payload: { "subject_ids": ["MATH","PHYS"], "period": "day", "max_sessions": 1 }
    period: "half_day" | "day" | "two_days"
    C1 uses max_sessions (count), C2 would use max_hours — same handler.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        subject_ids = self.resolve_ids(
            constraint.payload.get("subject_ids"),
            list(context.sessions_by_subject.keys())
        )
        max_s = constraint.payload.get("max_sessions", constraint.payload.get("max_hours", 1))
        period = constraint.payload.get("period", "day")

        for class_obj in context.classes:
            for subject_id in subject_ids:
                sessions = context.get_sessions_for_class_subject(class_obj.id, subject_id)
                if not sessions:
                    continue

                if period == "day":
                    windows = [(day, context.time.all_slots) for day in context.time.days]
                elif period == "half_day":
                    windows = [(day, slots) for day in context.time.days
                               for slots in [context.time.morning_slots, context.time.afternoon_slots]]
                elif period == "two_days":
                    windows = []
                    for i in range(len(context.time.days) - 1):
                        d1, d2 = context.time.days[i], context.time.days[i + 1]
                        combined = [(d1, s) for s in context.time.all_slots] + [(d2, s) for s in context.time.all_slots]
                        windows.append((f"{d1}_{d2}", combined))
                    # Reformat for two_days
                    for day_label, day_slots in windows:
                        vars_ = [
                            context.x[key]
                            for session in sessions
                            for key in context.x
                            if key[0] == session.id and (key[1], key[2]) in [(d, s) for d, s in day_slots]
                        ]
                        if not vars_:
                            continue
                        if constraint.priority == "hard":
                            model.add(sum(vars_) <= max_s)
                        else:
                            self.add_soft_penalty(model, context, sum(vars_) - max_s, constraint.weight, len(vars_), f"c1_{class_obj.id}_{subject_id}_{day_label}")
                    continue

                for day_label, slot_group in windows:
                    day = day_label if period == "day" else day_label
                    vars_ = [
                        context.x[key]
                        for session in sessions
                        for key in context.x
                        if key[0] == session.id and key[1] == day and key[2] in slot_group
                    ]
                    if not vars_:
                        continue
                    if constraint.priority == "hard":
                        model.add(sum(vars_) <= max_s)
                    else:
                        self.add_soft_penalty(
                            model, context,
                            sum(vars_) - max_s,
                            constraint.weight, len(vars_),
                            f"c1_{class_obj.id}_{subject_id}_{day_label}"
                        )