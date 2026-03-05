# B5 — Teacher Free Days (Both, Vague 2)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class B5FreeDays(BaseConstraint):
    """
    B5 — teacher_free_days | Hard or Soft | Vague 2
    Payload: { "teacher_id": "T1", "min_free_days": 1 }
    Logic: Teacher must have at least N full days with zero sessions.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        teacher_id = str(constraint.payload.get("teacher_id", ""))
        min_free = constraint.payload.get("min_free_days", 1)
        if not teacher_id or teacher_id not in context.teacher_by_id:
            return

        sessions = context.sessions_by_teacher.get(teacher_id, [])
        busy_days = []
        for day in context.time.days:
            vars_ = [
                context.x[key]
                for session in sessions
                for key in context.x
                if key[0] == session.id and key[1] == day
            ]
            if vars_:
                is_busy = model.new_bool_var(f"b5_busy_{teacher_id}_{day}")
                model.add(sum(vars_) >= 1).only_enforce_if(is_busy)
                model.add(sum(vars_) == 0).only_enforce_if(is_busy.negated())
                busy_days.append(is_busy)

        max_busy = len(context.time.days) - min_free
        if constraint.priority == "hard":
            model.add(sum(busy_days) <= max_busy)
        else:
            self.add_soft_penalty(
                model, context,
                sum(busy_days) - max_busy,
                constraint.weight, len(context.time.days),
                f"b5_{teacher_id}"
            )