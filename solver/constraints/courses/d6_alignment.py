# D6 — Subject Alignment (Hard, Vague 1)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint


class D6SubjectAlignment(BaseConstraint):
    """
    D6 — subject_alignment | Hard | Vague 1
    Payload: { "subject_id": "LANG_EN", "class_ids": ["6A","6B","6C"] }
    Logic: All listed classes have this subject at the EXACT SAME (day, slot).
    Used when students switch between classes for language levels.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        subject_id = str(constraint.payload.get("subject_id", ""))
        class_ids = [str(c) for c in constraint.payload.get("class_ids", [])]

        if len(class_ids) < 2:
            return

        class_sessions = {
            cid: context.get_sessions_for_class_subject(cid, subject_id)
            for cid in class_ids
        }

        max_sessions = max((len(v) for v in class_sessions.values()), default=0)

        for sess_idx in range(max_sessions):
            sessions_at_idx = {
                cid: class_sessions[cid][sess_idx]
                for cid in class_ids
                if sess_idx < len(class_sessions[cid])
            }
            if len(sessions_at_idx) < 2:
                continue

            ref_class = list(sessions_at_idx.keys())[0]
            ref_session = sessions_at_idx[ref_class]

            for day in context.time.days:
                for slot in context.time.all_slots:
                    ref_vars = [
                        context.x[key] for key in context.x
                        if key[0] == ref_session.id and key[1] == day and key[2] == slot
                    ]
                    if not ref_vars:
                        continue
                    for other_class, other_session in sessions_at_idx.items():
                        if other_class == ref_class:
                            continue
                        other_vars = [
                            context.x[key] for key in context.x
                            if key[0] == other_session.id and key[1] == day and key[2] == slot
                        ]
                        if other_vars:
                            for rv in ref_vars:
                                model.add(sum(other_vars) == 1).only_enforce_if(rv)