from ortools.sat.python import cp_model
from core.context import SolverContext


def create_variables(model: cp_model.CpModel, context: SolverContext, config) -> None:
    """
    Create x[session_id, day, slot, room_id] binary variables.
    Only creates variables for valid (room_type matches, capacity >= class_size) combinations.
    A1 (capacity) is enforced here as domain reduction — not a separate constraint.
    """
    for session in context.sessions:
        allowed_rooms = context.allowed_rooms_for_session(session)
        for day in context.time.days:
            # Get valid slots for this day from config
            valid_slots = config.time.get_slots_for_day(day)
            lunch = config.time.get_lunch_slot_for_day(day)
            
            # Also apply class available_days restriction
            cls = next((c for c in context.classes if c.id == session.class_id), None)
            if cls and hasattr(cls, 'available_days') and cls.available_days and day not in cls.available_days:
                continue
            
            for slot in valid_slots:
                # For multi-slot sessions, check full block fits
                if session.slot_duration > 1:
                    block = list(range(slot, slot + session.slot_duration))
                    # All slots in block must exist in valid_slots for this day
                    if not all(s in valid_slots for s in block):
                        continue
                    # Block must not cross lunch
                    if lunch is not None and lunch in block:
                        continue
                
                for room in allowed_rooms:
                    key = (session.id, day, slot, room.id)
                    context.x[key] = model.new_bool_var(f"x_{session.id}_{day}_{slot}_{room.id}")


def apply_base_constraints(model: cp_model.CpModel, context: SolverContext, config) -> None:
    """
    4 mandatory constraints — always applied, cannot be disabled by user.
    """
    # 1. Each session assigned exactly once
    for session in context.sessions:
        vars_ = context.get_vars_for_session(session.id)
        if not vars_:
            raise ValueError(
                f"Session {session.id} has no valid room/slot combinations. "
                f"Check room types ({session.allowed_room_types}) and capacity vs class size ({session.class_size})."
            )
        model.add(sum(vars_) == 1)

    # 2. No teacher double-booking — same logic
    for teacher in config.teachers:
        for day in config.time.days:
            valid_slots = config.time.get_slots_for_day(day)
            for slot_s in valid_slots:
                vars_occupying = []
                for session in context.sessions:
                    if teacher.id not in session.teacher_ids:
                        continue
                    for start in valid_slots:
                        if not (start <= slot_s < start + session.slot_duration):
                            continue
                        for room in config.rooms:
                            key = (session.id, day, start, room.id)
                            if key in context.x:
                                vars_occupying.append(context.x[key])
                if len(vars_occupying) > 1:
                    model.add(sum(vars_occupying) <= 1)

    # 3. No class double-booking — no two sessions can occupy same slot for same class
    for cls in config.classes:
        for day in config.time.days:
            valid_slots = config.time.get_slots_for_day(day)
            for slot_s in valid_slots:
                vars_occupying = []
                for session in context.sessions:
                    if session.class_id != cls.id:
                        continue
                    for start in valid_slots:
                        # Does this session starting at 'start' occupy slot_s?
                        if not (start <= slot_s < start + session.slot_duration):
                            continue
                        for room in config.rooms:
                            key = (session.id, day, start, room.id)
                            if key in context.x:
                                vars_occupying.append(context.x[key])
                if len(vars_occupying) > 1:
                    model.add(sum(vars_occupying) <= 1)

    # 4. No room double-booking — same logic
    for room in config.rooms:
        for day in config.time.days:
            valid_slots = config.time.get_slots_for_day(day)
            for slot_s in valid_slots:
                vars_occupying = []
                for session in context.sessions:
                    for start in valid_slots:
                        if not (start <= slot_s < start + session.slot_duration):
                            continue
                        key = (session.id, day, start, room.id)
                        if key in context.x:
                            vars_occupying.append(context.x[key])
                if len(vars_occupying) > 1:
                    model.add(sum(vars_occupying) <= 1)


def apply_teacher_availability_domain_reduction(model: cp_model.CpModel, context: SolverContext) -> None:
    """
    Block variables where teacher is unavailable.
    availability[day] = AVAILABLE slots. Missing day = fully unavailable.
    """
    for teacher in context.teachers:
        for day in context.time.days:
            available = teacher.available_slots.get(day, [])
            blocked = [s for s in context.time.all_slots if s not in available]
            for slot in blocked:
                for session in context.sessions_by_teacher.get(teacher.id, []):
                    for key in list(context.x.keys()):
                        if key[0] == session.id and key[1] == day and key[2] == slot:
                            model.add(context.x[key] == 0)