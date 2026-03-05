# C10 — Weekly Volume (Hard, Vague 0)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint


class C10WeeklyVolume(BaseConstraint):
    """
    C10 — subject_weekly_volume | Hard | Vague 0
    Payload: {} (implicit)
    Already enforced by BASE constraint 1 (each session assigned exactly once)
    + session expansion which creates exactly slots_per_week sessions.
    This file exists only as a registry entry so the constraint type is accepted.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        pass  # Enforced by base constraint 1 + session expansion