# A5 — Minimize Room Changes (Soft, Vague 1)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class A5MinimizeRoomChanges(BaseConstraint):
    """
    A5 — minimize_classroom_changes | Soft | Vague 1
    Payload: { "class_ids": "ALL" }
    Logic: Penalize each room change a class makes during a day.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        class_ids = self.resolve_ids(
            constraint.payload.get("class_ids"),
            [c.id for c in context.classes]
        )
        for class_id in class_ids:
            sessions = context.sessions_by_class.get(class_id, [])
            if len(sessions) < 2:
                continue
            for day in context.time.days:
                # For each pair of consecutive slots, penalize if rooms differ
                for slot in range(context.time.slots_per_day - 1):
                    next_slot = slot + 1
                    if slot == context.time.lunch_slot or next_slot == context.time.lunch_slot:
                        continue
                    for room1 in context.rooms:
                        for room2 in context.rooms:
                            if room1.id == room2.id:
                                continue
                            # Find sessions at slot in room1 and next_slot in room2
                            for s1 in sessions:
                                k1 = (s1.id, day, slot, room1.id)
                                if k1 not in context.x:
                                    continue
                                for s2 in sessions:
                                    if s1.id == s2.id:
                                        continue
                                    k2 = (s2.id, day, next_slot, room2.id)
                                    if k2 not in context.x:
                                        continue
                                    # Both assigned → room change happened
                                    change = model.new_bool_var(f"a5_change_{class_id}_{day}_{slot}_{room1.id}_{room2.id}")
                                    model.add_bool_and([context.x[k1], context.x[k2]]).only_enforce_if(change)
                                    context.penalty_terms.append(constraint.weight * change)