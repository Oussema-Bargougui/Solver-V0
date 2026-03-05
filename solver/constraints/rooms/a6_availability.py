# A6 — Room Availability (Hard, Vague 0)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class A6RoomAvailability(BaseConstraint):
    """
    A6 — classrooms_availability | Hard | Vague 0
    Payload: { "room_id": "LAB1", "availability": { "MON": [0,1,2,4,5], "WED": [0,1,2] } }
    availability[day] = AVAILABLE slot indices. Missing day = room closed all day.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        room_id = str(constraint.payload.get("room_id", ""))
        availability = constraint.payload.get("availability", {})
        if not room_id or room_id not in context.room_by_id:
            return
        for day in context.time.days:
            available = availability.get(day, [])
            blocked = [s for s in context.time.all_slots if s not in available]
            for slot in blocked:
                for key in list(context.x.keys()):
                    if key[1] == day and key[2] == slot and key[3] == room_id:
                        model.add(context.x[key] == 0)