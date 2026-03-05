# A2 — Specialized Rooms (Hard, Vague 1)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class A2SpecializedRooms(BaseConstraint):
    """
    A2 — specialized_classrooms | Hard | Vague 1
    Payload: { "type_value": { "lab": ["PHYS","CHEM"], "gym": ["PE"] } }
    Logic: Subjects in type_value[room_type] can ONLY use rooms of that type.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        type_value = constraint.payload.get("type_value", {})
        subject_required_type: dict[str, str] = {}
        for room_type, subject_ids in type_value.items():
            for sid in subject_ids:
                subject_required_type[str(sid)] = room_type

        for session in context.sessions:
            required_type = subject_required_type.get(session.subject_id)
            if required_type is None:
                continue
            for key in list(context.x.keys()):
                if key[0] == session.id:
                    room = context.room_by_id.get(key[3])
                    if room and room.type != required_type:
                        model.add(context.x[key] == 0)