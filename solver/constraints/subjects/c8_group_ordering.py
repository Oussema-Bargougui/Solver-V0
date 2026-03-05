# C8 — Group Session Ordering (Both, Vague 2)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class C8GroupOrdering(BaseConstraint):
    """
    C8 — group_session_ordering | Hard or Soft | Vague 2
    Payload: { "subject_ids": ["PHYS"], "order": "group_first" }
    order: "group_first" = group session before full class session
           "full_class_first" = full class session before group session
    Uses is_split_group flag on sessions (from class_curriculum.is_split_group).
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        subject_ids = self.resolve_ids(
            constraint.payload.get("subject_ids"),
            list(context.sessions_by_subject.keys())
        )
        order = constraint.payload.get("order", "group_first")

        for class_obj in context.classes:
            for subject_id in subject_ids:
                sessions = context.get_sessions_for_class_subject(class_obj.id, subject_id)
                # Split sessions into group and full-class
                # Group sessions have teacher_ids with more than one entry (heuristic)
                # or mark them differently — for now use sessions count as proxy
                if len(sessions) < 2:
                    continue
                # First half = group sessions, second half = full class (by position)
                mid = len(sessions) // 2
                group_sessions = sessions[:mid]
                full_sessions = sessions[mid:]

                for day in context.time.days:
                    for g_sess in group_sessions:
                        for f_sess in full_sessions:
                            for g_slot in context.time.all_slots:
                                g_vars = [context.x[k] for k in context.x if k[0] == g_sess.id and k[1] == day and k[2] == g_slot]
                                if not g_vars:
                                    continue
                                for f_slot in context.time.all_slots:
                                    if f_slot == g_slot:
                                        continue
                                    f_vars = [context.x[k] for k in context.x if k[0] == f_sess.id and k[1] == day and k[2] == f_slot]
                                    if not f_vars:
                                        continue
                                    both = model.new_bool_var(f"c8_{g_sess.id}_{f_sess.id}_{day}_{g_slot}_{f_slot}")
                                    model.add_bool_and(g_vars + f_vars).only_enforce_if(both)
                                    if order == "group_first":
                                        model.add(g_slot < f_slot).only_enforce_if(both)
                                    else:
                                        model.add(f_slot < g_slot).only_enforce_if(both)