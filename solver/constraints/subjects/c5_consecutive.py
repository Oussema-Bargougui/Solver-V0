# C5 — Consecutive Blocks (Both, Vague 1)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class C5ConsecutiveBlock(BaseConstraint):
    """
    C5 — subject_consecutive_block | Hard or Soft | Vague 1
    Payload: { "subject_ids": ["PHYS","CHEM"], "block_size": 2 }
    Logic: sessions must be assigned to consecutive slots on the same day.
    Cannot cross lunch or day boundaries.
    slots_per_week must be divisible by block_size.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        subject_ids = self.resolve_ids(
            constraint.payload.get("subject_ids"),
            list(context.sessions_by_subject.keys())
        )
        block_size = constraint.payload.get("block_size", 2)
        lunch = context.time.lunch_slot

        # Valid block start slots: block cannot cross lunch or end of day
        valid_starts = [
            s for s in context.time.all_slots
            if s + block_size - 1 < context.time.slots_per_day
            and lunch not in range(s, s + block_size)
        ]

        for class_obj in context.classes:
            for subject_id in subject_ids:
                sessions = context.get_sessions_for_class_subject(class_obj.id, subject_id)
                if not sessions:
                    continue

                blocks = [sessions[i:i+block_size] for i in range(0, len(sessions), block_size)]

                for block_idx, block_sessions in enumerate(blocks):
                    if len(block_sessions) < block_size:
                        continue

                    block_placement_vars = []
                    for day in context.time.days:
                        for start in valid_starts:
                            slots_in_block = list(range(start, start + block_size))
                            placement_vars = []
                            valid = True
                            for i, session in enumerate(block_sessions):
                                slot = slots_in_block[i]
                                vars_ = [
                                    context.x[key] for key in context.x
                                    if key[0] == session.id and key[1] == day and key[2] == slot
                                ]
                                if not vars_:
                                    valid = False
                                    break
                                placement_vars.extend(vars_)

                            if valid and placement_vars:
                                bv = model.new_bool_var(f"c5_block_{class_obj.id}_{subject_id}_{block_idx}_{day}_{start}")
                                for var in placement_vars:
                                    model.add(var == 1).only_enforce_if(bv)
                                block_placement_vars.append(bv)

                    if block_placement_vars:
                        if constraint.priority == "hard":
                            model.add(sum(block_placement_vars) == 1)
                        else:
                            not_in_block = model.new_bool_var(f"c5_noblock_{class_obj.id}_{subject_id}_{block_idx}")
                            model.add(sum(block_placement_vars) == 0).only_enforce_if(not_in_block)
                            model.add(sum(block_placement_vars) >= 1).only_enforce_if(not_in_block.negated())
                            context.penalty_terms.append(constraint.weight * not_in_block)