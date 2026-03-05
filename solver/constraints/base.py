from abc import ABC, abstractmethod
from typing import Any, List
from ortools.sat.python import cp_model
from core.context import SolverContext
from dto.request import ConstraintDTO


class BaseConstraint(ABC):

    @abstractmethod
    def apply(self, model: cp_model.CpModel, context: SolverContext, constraint: ConstraintDTO) -> None:
        pass

    def add_soft_penalty(self, model, context, violation_expr, weight: int, upper_bound: int, name: str) -> None:
        violation = model.new_int_var(0, upper_bound, f"viol_{name}")
        model.add(violation >= violation_expr)
        context.penalty_terms.append(weight * violation)

    def resolve_ids(self, ids_field: Any, all_ids: List[str]) -> List[str]:
        if ids_field == "ALL" or ids_field is None:
            return all_ids
        if isinstance(ids_field, list):
            return [str(i) for i in ids_field]
        return all_ids