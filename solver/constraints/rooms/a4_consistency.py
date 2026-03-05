# A4 — Room Consistency (Both, Vague 1)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class A4RoomConsistency(BaseConstraint):
    """
    A4 — classroom_consistency | Hard or Soft | Vague 1
    Payload: { "scope_entity": "class", "entity_id": "6A", "room_ids": ["R1","R2"] }
    scope_entity: "class" | "teacher" | "subject"
    Hard: entity can ONLY use listed rooms.
    Soft: penalty per session in non-listed room.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        scope_entity = constraint.payload.get("scope_entity", "class")
        entity_id = str(constraint.payload.get("entity_id", ""))
        allowed_room_ids = [str(r) for r in constraint.payload.get("room_ids", [])]

        if not entity_id or not allowed_room_ids:
            return

        # Find all sessions for this entity
        if scope_entity == "class":
            target_sessions = context.sessions_by_class.get(entity_id, [])
        elif scope_entity == "teacher":
            target_sessions = context.sessions_by_teacher.get(entity_id, [])
        elif scope_entity == "subject":
            target_sessions = context.sessions_by_subject.get(entity_id, [])
        else:
            return

        for session in target_sessions:
            for key in list(context.x.keys()):
                if key[0] == session.id and key[3] not in allowed_room_ids:
                    if constraint.priority == "hard":
                        model.add(context.x[key] == 0)
                    else:
                        self.add_soft_penalty(
                            model, context,
                            context.x[key],
                            constraint.weight, 1,
                            f"a4_{entity_id}_{key[1]}_{key[2]}"
                        )