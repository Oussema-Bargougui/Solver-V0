# E3 — Class Reserved Slot (Hard, Vague 2)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint


class E3ReservedSlot(BaseConstraint):
    """
    E3 — class_reserved_slot | Hard | Vague 2
    Payload: { "class_id": "6A", "reserved_slots": { "THU": [4,5] }, "activity_name": "Study hall" }
    Logic: Block these slots for the class (reserved for non-curriculum activity).
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        class_id = str(constraint.payload.get("class_id", ""))
        reserved = constraint.payload.get("reserved_slots", {})
        if not class_id or class_id not in context.class_by_id:
            return
        for day, slots in reserved.items():
            for slot in slots:
                for session in context.sessions_by_class.get(class_id, []):
                    for key in list(context.x.keys()):
                        if key[0] == session.id and key[1] == day and key[2] == slot:
                            model.add(context.x[key] == 0)