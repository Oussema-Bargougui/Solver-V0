# A1 — Room Capacity (Hard, Vague 0)
# Already enforced via domain reduction in create_variables().
# This file exists as a registry entry only — no additional logic needed.
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint

class A1Capacity(BaseConstraint):
    """
    A1 — classrooms_capacity | Hard | Vague 0
    Payload: {} (implicit — uses room.capacity and class.size from config)
    Logic: Already applied in create_variables() as domain reduction.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        pass  # Handled in model_builder.create_variables()