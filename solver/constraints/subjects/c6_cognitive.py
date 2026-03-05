# C6 — Cognitive Weight Limit (Both, Vague 2)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class C6CognitiveWeight(BaseConstraint):
    """
    C6 — cognitive_weight_limit | Hard or Soft | Vague 2
    Payload: {
        "cognitive_weights": { "MATH": 5, "PHYS": 4, "PE": 1 },
        "max_weight_per_day": 18,
        "max_weight_per_half_day": 10
    }
    Logic: Sum of (weight * sessions) per class per day/half-day must not exceed limit.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        weights = constraint.payload.get("cognitive_weights", {})
        max_day = constraint.payload.get("max_weight_per_day")
        max_half = constraint.payload.get("max_weight_per_half_day")

        for class_obj in context.classes:
            for day in context.time.days:
                if max_day is not None:
                    weighted_sum = sum(
                        int(weights.get(session.subject_id, 0)) * context.x[key]
                        for session in context.sessions_by_class.get(class_obj.id, [])
                        for key in context.x
                        if key[0] == session.id and key[1] == day
                        if weights.get(session.subject_id, 0) > 0
                    )
                    if constraint.priority == "hard":
                        model.add(weighted_sum <= max_day)
                    else:
                        self.add_soft_penalty(
                            model, context,
                            weighted_sum - max_day,
                            constraint.weight, max_day * 2,
                            f"c6_day_{class_obj.id}_{day}"
                        )

                if max_half is not None:
                    for slot_group in [context.time.morning_slots, context.time.afternoon_slots]:
                        weighted_half = sum(
                            int(weights.get(session.subject_id, 0)) * context.x[key]
                            for session in context.sessions_by_class.get(class_obj.id, [])
                            for key in context.x
                            if key[0] == session.id and key[1] == day and key[2] in slot_group
                            if weights.get(session.subject_id, 0) > 0
                        )
                        if constraint.priority == "hard":
                            model.add(weighted_half <= max_half)
                        else:
                            self.add_soft_penalty(
                                model, context,
                                weighted_half - max_half,
                                constraint.weight, max_half * 2,
                                f"c6_half_{class_obj.id}_{day}_{slot_group[0]}"
                            )