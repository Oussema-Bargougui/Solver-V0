# B6 — Max Working Half Days (Soft, Vague 2)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class B6MaxWorkingHalfDays(BaseConstraint):
    """
    B6 — teacher_max_working_half_days | Soft | Vague 2
    Payload: { "teacher_id": "T1", "max_half_days": 7 }
    Logic: Cap number of working half-days from above (complement of B4).
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        teacher_id = str(constraint.payload.get("teacher_id", ""))
        max_half = constraint.payload.get("max_half_days", 8)
        if not teacher_id or teacher_id not in context.teacher_by_id:
            return

        sessions = context.sessions_by_teacher.get(teacher_id, [])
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
                    is_busy = model.new_bool_var(f"b6_busy_{teacher_id}_{day}_{slots_group[0]}")
                    model.add(sum(vars_) >= 1).only_enforce_if(is_busy)
                    model.add(sum(vars_) == 0).only_enforce_if(is_busy.negated())
                    busy_half_days.append(is_busy)

        total = len(context.time.days) * 2
        if constraint.priority == "hard":
            model.add(sum(busy_half_days) <= max_half)
        else:
            self.add_soft_penalty(
                model, context,
                sum(busy_half_days) - max_half,
                constraint.weight, total,
                f"b6_{teacher_id}"
            )