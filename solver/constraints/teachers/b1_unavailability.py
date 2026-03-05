# B1 — Teacher Unavailability (Hard, Vague 0)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class B1TeacherUnavailability(BaseConstraint):
    """
    B1 — teacher_availability | Hard | Vague 0
    Payload: { "teacher_id": "T1", "unavailable_slots": { "WED": [3,4,5], "FRI": [4,5] } }
    Logic: Block specific day+slot for a teacher (admin-set hard blocks).
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        teacher_id = str(constraint.payload.get("teacher_id", ""))
        unavailable = constraint.payload.get("unavailable_slots", {})
        if not teacher_id or teacher_id not in context.teacher_by_id:
            return
        for day, slots in unavailable.items():
            for slot in slots:
                for session in context.sessions_by_teacher.get(teacher_id, []):
                    for key in list(context.x.keys()):
                        if key[0] == session.id and key[1] == day and key[2] == slot:
                            model.add(context.x[key] == 0)