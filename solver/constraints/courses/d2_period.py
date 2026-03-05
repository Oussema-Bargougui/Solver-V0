# D2 — Schedule Period (Hard, Vague 0)
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO
from constraints.base import BaseConstraint


class D2SchedulePeriod(BaseConstraint):
    """
    D2 — schedule_period | Hard | Vague 0
    Payload: { "period_type": "week", "weeks": 1 }
    MVP always uses one repeating week. No additional constraint needed.
    Registry entry exists so this type is accepted without error.
    """
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        pass  # One-week schedule is default behavior