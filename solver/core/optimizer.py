# core/optimizer.py
import time
import logging
from typing import List
from ortools.sat.python import cp_model

from dto.request import SolverRequest
from dto.response import SolverResponse, ScheduledSession
from core.context import SolverContext
from core.domain import Session, Room, Teacher, Class, TimeStructure
from core.session_builder import expand_sessions
from core.model_builder import (
    create_variables,
    apply_base_constraints,
    apply_teacher_availability_domain_reduction,
)
from constraints.registry import CONSTRAINT_REGISTRY

logger = logging.getLogger(__name__)


def solve(request: SolverRequest) -> SolverResponse:
    start_time = time.time()
    try:
        # 1. Build domain objects
        # Use legacy fields for backward compatibility, but config is passed for new format
        slots_per_day = request.config.time.slots_per_day or 6
        lunch_slot = request.config.time.lunch_slot or 3
        time_struct = TimeStructure(
            days=request.config.time.days,
            slots_per_day=slots_per_day,
            lunch_slot=lunch_slot,
        )
        rooms = [Room(id=r.id, capacity=r.capacity, type=r.type) for r in request.config.rooms]
        teachers = [Teacher(id=t.id, name=t.name, available_slots=t.availability) for t in request.config.teachers]
        classes = [Class(id=c.id, size=c.size, available_days=c.available_days) for c in request.config.classes]

        # 2. Expand sessions
        sessions = expand_sessions(request.config)
        if not sessions:
            return SolverResponse(status="ERROR", message="No sessions to schedule.", solve_time_seconds=time.time() - start_time)

        logger.info(f"Sessions: {len(sessions)} | Classes: {len(classes)} | Teachers: {len(teachers)} | Rooms: {len(rooms)}")

        # 3. Build context
        context = SolverContext(time=time_struct, sessions=sessions, rooms=rooms, teachers=teachers, classes=classes)
        context.build_lookups()

        # 4. Create model and variables
        model = cp_model.CpModel()
        create_variables(model, context, request.config)

        if not context.x:
            return SolverResponse(
                status="ERROR",
                message="No valid variable combinations. Check room types, capacity, and class sizes.",
                solve_time_seconds=time.time() - start_time,
            )

        # 5. Apply base constraints (always on)
        apply_base_constraints(model, context, request.config)

        # 6. Apply teacher availability domain reduction (from config, not constraints array)
        apply_teacher_availability_domain_reduction(model, context)

        # 7. Apply user-selected constraints from registry
        skipped = []
        for constraint in request.constraints:
            handler = CONSTRAINT_REGISTRY.get(constraint.type)
            if handler is None:
                skipped.append(constraint.type)
                logger.warning(f"Unknown constraint type skipped: {constraint.type}")
                continue
            try:
                handler.apply(model, context, constraint)
                logger.debug(f"Applied: {constraint.id} ({constraint.type})")
            except Exception as e:
                logger.error(f"Error in constraint {constraint.id} ({constraint.type}): {e}")

        if skipped:
            logger.warning(f"Skipped {len(skipped)} unknown constraint types: {skipped}")

        # 8. Set objective: minimize soft violations
        if context.penalty_terms:
            model.minimize(sum(context.penalty_terms))

        # 9. Solve
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = request.solver_config.max_time_seconds
        solver.parameters.random_seed = request.solver_config.seed
        solver.parameters.num_search_workers = 4
        solver.parameters.log_search_progress = False

        logger.info(f"Solving (timeout={request.solver_config.max_time_seconds}s)...")
        status = solver.solve(model)
        solve_time = time.time() - start_time
        logger.info(f"Done: {solver.status_name(status)} in {solve_time:.2f}s")

        # 10. Return result
        if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            timetable = _extract_timetable(solver, context)
            return SolverResponse(
                status="OPTIMAL" if status == cp_model.OPTIMAL else "FEASIBLE",
                timetable=timetable,
                score=float(solver.objective_value) if context.penalty_terms else 0.0,
                solve_time_seconds=solve_time,
                sessions_count=len(timetable),
            )
        elif status == cp_model.INFEASIBLE:
            return SolverResponse(
                status="INFEASIBLE",
                message="No valid timetable with current constraints. Try relaxing hard constraints.",
                solve_time_seconds=solve_time,
            )
        else:
            return SolverResponse(
                status="TIMEOUT",
                message=f"No solution within {request.solver_config.max_time_seconds}s.",
                solve_time_seconds=solve_time,
            )
    except Exception as e:
        logger.exception("Unexpected solver error")
        return SolverResponse(status="ERROR", message=str(e), solve_time_seconds=time.time() - start_time)


def _extract_timetable(solver: cp_model.CpSolver, context: SolverContext) -> List[ScheduledSession]:
    session_map = {s.id: s for s in context.sessions}
    timetable = []
    for key, var in context.x.items():
        if solver.value(var) == 1:
            session_id, day, slot, room_id = key
            session = session_map[session_id]
            timetable.append(ScheduledSession(
                session_id=session_id,
                class_id=session.class_id,
                subject_id=session.subject_id,
                teacher_id=session.teacher_ids[0],
                room_id=room_id,
                day=day,
                slot=slot,
            ))
    timetable.sort(key=lambda s: (s.class_id, s.day, s.slot))
    return timetable