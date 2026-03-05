# B4 — Teacher Free Half Days (Both, Vague 2)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class B4FreeHalfDays(BaseConstraint):
    """
    B4 — teacher_free_half_days | Hard or Soft | Vague 2
    Payload: { "teacher_id": "T1", "min_free_half_days": 3 }
    Logic: Teacher must have at least N half-days with zero sessions.
    A half-day is free if sum of sessions in it = 0.
    Total half-days = len(days) * 2
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        teacher_id = str(constraint.payload.get("teacher_id", ""))
        min_free = constraint.payload.get("min_free_half_days", 1)
        if not teacher_id or teacher_id not in context.teacher_by_id:
            return

        sessions = context.sessions_by_teacher.get(teacher_id, [])
        total_half_days = len(context.time.days) * 2

        # For each half-day, create a bool: is_busy (has at least 1 session)
        busy_half_days = []
        for day in context.time.days:
            for slots_group in [context.time.morning_slots, context.time.afternoon_slots]:
                vars_ = [
                    context.x[key]
                    for session in sessions
                    for key in context.x
                    if key[0] == session.id and key[1] == day and key[2] in slots_group
                ]
                if vars_:
                    is_busy = model.new_bool_var(f"b4_busy_{teacher_id}_{day}_{slots_group[0]}")
                    model.add(sum(vars_) >= 1).only_enforce_if(is_busy)
                    model.add(sum(vars_) == 0).only_enforce_if(is_busy.negated())
                    busy_half_days.append(is_busy)

        max_busy = total_half_days - min_free
        if constraint.priority == "hard":
            model.add(sum(busy_half_days) <= max_busy)
        else:
            self.add_soft_penalty(
                model, context,
                sum(busy_half_days) - max_busy,
                constraint.weight, total_half_days,
                f"b4_{teacher_id}"
            )