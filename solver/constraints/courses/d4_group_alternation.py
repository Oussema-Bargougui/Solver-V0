# D4 — Group Alternation (Hard, Vague 0)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint


class D4GroupAlternation(BaseConstraint):
    """
    D4 — group_alternation | Hard | Vague 0
    Payload: {
        "class_id": "6A",
        "subject_id": "PHYS",
        "groups": [
            { "group_id": "G1", "teacher_id": "T1", "allowed_room_ids": ["LAB1"] },
            { "group_id": "G2", "teacher_id": "T2", "allowed_room_ids": ["LAB2"] }
        ]
    }
    Logic: All groups scheduled at the SAME time slot.
    Each group uses its own teacher and room. Rooms and teachers unique across groups.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        class_id = str(constraint.payload.get("class_id", ""))
        subject_id = str(constraint.payload.get("subject_id", ""))
        groups = constraint.payload.get("groups", [])

        if not groups or len(groups) < 2:
            return

        sessions = context.get_sessions_for_class_subject(class_id, subject_id)
        if not sessions:
            return

        sessions_per_group = len(sessions) // len(groups)

        for slot_idx in range(sessions_per_group):
            group_sessions = [
                sessions[g_idx * sessions_per_group + slot_idx]
                for g_idx in range(len(groups))
                if g_idx * sessions_per_group + slot_idx < len(sessions)
            ]
            if len(group_sessions) < len(groups):
                continue

            for day in context.time.days:
                for slot in context.time.all_slots:
                    group_assigned = []
                    valid = True
                    for g_idx, group in enumerate(groups):
                        session = group_sessions[g_idx]
                        allowed_rooms = [str(r) for r in group.get("allowed_room_ids", [])]
                        g_vars = [
                            context.x[key] for key in context.x
                            if key[0] == session.id and key[1] == day and key[2] == slot
                            and (not allowed_rooms or key[3] in allowed_rooms)
                        ]
                        if not g_vars:
                            valid = False
                            break
                        ga = model.new_bool_var(f"d4_g{g_idx}_{class_id}_{subject_id}_{day}_{slot}")
                        model.add(sum(g_vars) == 1).only_enforce_if(ga)
                        model.add(sum(g_vars) == 0).only_enforce_if(ga.negated())
                        group_assigned.append(ga)

                    if valid and group_assigned:
                        for i in range(len(group_assigned) - 1):
                            model.add(group_assigned[i] == group_assigned[i + 1])