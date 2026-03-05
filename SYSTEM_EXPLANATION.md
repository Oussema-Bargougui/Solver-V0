# Smart Calendar Solver - Complete System Explanation

## 📚 Table of Contents
1. [What Does This System Do?](#what-does-this-system-do)
2. [High-Level Architecture](#high-level-architecture)
3. [Core Concepts](#core-concepts)
4. [Request → Response Flow](#request--response-flow)
5. [File-by-File Explanation](#file-by-file-explanation)
6. [How Constraints Work](#how-constraints-work)
7. [The Solving Algorithm (CP-SAT)](#the-solving-algorithm-cp-sat)
8. [Multi-Slot Sessions](#multi-slot-sessions)
9. [Testing Approach](#testing-approach)
10. [Summary](#summary)

---

## What Does This System Do?

**In simple words:** This is an automatic school timetable generator. It takes information about:
- Classes (students groups like 6A, 6B)
- Teachers (who teaches what subjects)
- Rooms (classrooms, labs, gyms)
- Time slots (when classes happen)
- Constraints (rules like "no teacher can be in two places at once")

And it figures out the best possible schedule that satisfies all the rules.

**Example:**
- Input: Class 6A needs 4 hours of Math, 2 hours of Physics, 2 hours of PE
- Output: A complete timetable showing what happens at every slot for every day

---

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    USER REQUEST                         │
│  (classes, teachers, rooms, constraints)            │
└──────────────────────┬──────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│              FASTAPI SERVER (main.py)                 │
│          HTTP Endpoint: POST /solve                      │
└──────────────────────┬──────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│          SOLVER ENGINE (optimizer.py)                   │
│  1. Parse input data                                   │
│  2. Create decision variables                          │
│  3. Apply constraints                                 │
│  4. Solve with OR-Tools CP-SAT                        │
└──────────────────────┬──────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│              TIMETABLE SOLUTION                         │
│  (what session happens where and when)                 │
└─────────────────────────────────────────────────────────────┘
```

---

## Core Concepts

### 1. **Session**
A session is one class period. It's the basic unit of scheduling.

**Example:**
- Session "6A_MATH_0": Class 6A has Math with Teacher T1
- Session "6A_PHYS_LAB_0": Class 6A has Physics Lab in LAB1 (2 slots)

**Session properties:**
- `id`: Unique identifier (e.g., "6A_MATH_0")
- `class_id`: Which class (e.g., "6A")
- `subject_id`: What subject (e.g., "MATH")
- `teacher_ids`: Who teaches it (e.g., ["T1"])
- `allowed_room_types`: Where can it happen (e.g., ["normal", "lab"])
- `slot_duration`: How many consecutive slots (e.g., 2 for a lab)

### 2. **Decision Variable (x)**
Each possible time/slot/room combination is a variable that can be:
- `0` = This session does NOT happen here
- `1` = This session DOES happen here

**Example:**
```
x[6A_MATH_0, MON, 1, R1] = 1  → 6A has Math at Monday slot 1 in R1
x[6A_MATH_0, MON, 2, R1] = 0  → 6A does NOT have Math at Monday slot 2 in R1
```

### 3. **Constraint**
A rule that must be satisfied. Two types:

**Hard Constraint (MUST satisfy):**
- "No teacher can be in two places at once"
- If violated → Schedule is invalid

**Soft Constraint (Try to satisfy):**
- "Teacher prefers morning slots"
- If violated → Add penalty score, but still valid

### 4. **Slot Duration**
Some sessions need multiple consecutive slots:
- Normal class: 1 slot (50 minutes)
- Lab: 2 slots (100 minutes)
- Exam: 3 slots (150 minutes)

A 2-slot session starting at slot 1 occupies slots 1 AND 2.

---

## Request → Response Flow

### Step 1: User Sends Request
```json
{
  "config": {
    "time": {
      "days": ["MON", "TUE", "WED"],
      "day_schedule": {
        "MON": {
          "slots": [
            {"index": 0, "start": "08:00", "duration_minutes": 50},
            {"index": 1, "start": "08:50", "duration_minutes": 50}
          ],
          "lunch_after_slot": 3
        }
      }
    },
    "rooms": [
      {"id": "R1", "capacity": 35, "type": "normal"}
    ],
    "teachers": [
      {"id": "T1", "name": "Math Teacher", "availability": {...}}
    ],
    "classes": [
      {
        "id": "6A",
        "size": 28,
        "subjects": [
          {
            "subject_id": "MATH",
            "teacher_ids": ["T1"],
            "session_groups": [
              {"count": 4, "slot_duration": 1, "allowed_room_types": ["normal"]}
            ]
          }
        ]
      }
    ]
  },
  "constraints": [
    {"id": "cst1", "type": "class_lunch_break", "priority": "hard", ...}
  ]
}
```

### Step 2: Server Receives Request
**File: `main.py`**
- FastAPI receives HTTP POST to `/solve`
- Validates the request format
- Calls `solve()` function from `optimizer.py`

### Step 3: Build Domain Objects
**File: `optimizer.py` → `session_builder.py`**

Converts raw JSON into Python objects:
- `TimeStructure`: Days, slots, lunch
- `Room`: ID, capacity, type
- `Teacher`: ID, name, availability
- `Class`: ID, size, subjects
- **`Session` objects**: Created from session_groups

**Example expansion:**
```python
# Input: MATH needs 4 sessions
# Output: Creates 4 Session objects
Session(id="6A_MATH_0", class_id="6A", subject_id="MATH", ...)
Session(id="6A_MATH_1", class_id="6A", subject_id="MATH", ...)
Session(id="6A_MATH_2", class_id="6A", subject_id="MATH", ...)
Session(id="6A_MATH_3", class_id="6A", subject_id="MATH", ...)
```

### Step 4: Create Decision Variables
**File: `model_builder.py` → `create_variables()`**

For each session, for each day, for each slot, for each valid room:
- Create variable `x[session, day, slot, room]`

**Example:**
```python
# For 6A_MATH_0:
x[6A_MATH_0, MON, 0, R1] = BoolVar()
x[6A_MATH_0, MON, 1, R1] = BoolVar()
x[6A_MATH_0, MON, 2, R1] = BoolVar()
...
```

**Domain Reduction (Optimization):**
Only create variables for VALID combinations:
- Room type must match session requirements
- Room capacity must be ≥ class size
- All slots must be valid for that day
- Multi-slot blocks must not cross lunch

### Step 5: Apply Constraints
**File: `model_builder.py` → `apply_base_constraints()`**

#### 4 Mandatory (Always Applied) Constraints:

**1. Each session assigned exactly once:**
```python
sum(x[6A_MATH_0, *, *, *]) == 1
# Session 6A_MATH_0 must be scheduled exactly once
```

**2. No teacher double-booking (with multi-slot support):**
```python
# For each teacher, each day, each slot:
# At most 1 session that OCCUPIES this slot
for teacher in teachers:
    for day in days:
        for slot_s in slots:
            vars_occupying = []
            for session in sessions:
                if teacher not in session.teachers: continue
                for start in valid_slots:
                    if not (start <= slot_s < start + session.slot_duration):
                        continue
                    for room in rooms:
                        vars_occupying.append(x[session, day, start, room])
            model.add(sum(vars_occupying) <= 1)
```

**3. No class double-booking (same logic as teacher)**
```python
# Class 6A can't have Math and Physics at same time
```

**4. No room double-booking (same logic)**
```python
# Room R1 can't host two classes at once
```

### Step 6: Apply User Constraints
**File: `constraints/registry.py` → `constraints/base.py`**

User selects constraints from the registry. Each constraint:
1. Implements `BaseConstraint`
2. Has an `apply()` method that adds rules to the model
3. Can be "hard" (must satisfy) or "soft" (add penalty)

**Example: Teacher Lunch Break**
```python
def apply(self, model, context, constraint):
    for teacher in context.teachers:
        for day in context.time.days:
            lunch_slot = context.time.get_lunch_slot_for_day(day)
            # Teacher cannot have any session occupying lunch slot
            for session in sessions_by_teacher[teacher.id]:
                for start_slot in valid_slots:
                    occupied = list(range(start_slot, start_slot + session.slot_duration))
                    if lunch_slot not in occupied:
                        continue
                    for room in rooms:
                        model.add(x[session.id, day, start_slot, room] == 0)
```

### Step 7: Solve with OR-Tools CP-SAT
**File: `optimizer.py`**

```python
solver = cp_model.CpSolver()
solver.parameters.max_time_in_seconds = 30  # Stop after 30 seconds
solver.parameters.random_seed = 42  # Reproducible results
status = solver.solve(model)
```

**CP-SAT (Constraint Programming - Satisfiability):**
- Google's powerful solver
- Finds assignment of 0/1 to all variables
- Satisfies all constraints
- Minimizes penalty (for soft constraints)

**Possible results:**
- `OPTIMAL`: Best possible solution found
- `FEASIBLE`: Good solution, but might not be best
- `INFEASIBLE`: Impossible to satisfy all constraints
- `TIMEOUT`: No solution found within time limit

### Step 8: Extract and Return Timetable
**File: `optimizer.py` → `_extract_timetable()`**

```python
# Find all variables set to 1
for key, var in context.x.items():
    if solver.value(var) == 1:
        session_id, day, slot, room_id = key
        timetable.append({
            "session_id": session_id,
            "class_id": class_id,
            "subject_id": subject_id,
            "teacher_id": teacher_id,
            "room_id": room_id,
            "day": day,
            "slot": slot
        })
```

Return to user as JSON:
```json
{
  "status": "OPTIMAL",
  "timetable": [
    {"session_id": "6A_MATH_0", "day": "MON", "slot": 1, "room_id": "R1", ...},
    ...
  ],
  "score": 0.0,
  "solve_time_seconds": 0.03
}
```

---

## File-by-File Explanation

### 📁 **Entry Point**
- **`main.py`**: FastAPI web server
  - `/health`: Check if server is running
  - `/solve`: Main endpoint for generating timetables

### 📁 **Data Transfer Objects (dto/)**
Define the structure of requests and responses.

- **`request.py`**:
  - `SolverRequest`: Complete input from user
  - `TimeConfigDTO`: Schedule configuration (days, slots, lunch)
  - `RoomDTO`, `TeacherDTO`, `ClassDTO`: Basic resources
  - `SubjectAssignmentDTO`: What subjects a class needs
  - `SessionGroupDTO`: Group of similar sessions (e.g., 4 Math classes)
  - `ConstraintDTO`: A single constraint rule

- **`response.py`**:
  - `SolverResponse`: Result with timetable, status, score
  - `ScheduledSession`: One row in the timetable

### 📁 **Core Logic (core/)**
- **`domain.py`**: Data structures
  - `Session`: Represents one class period
  - `Room`, `Teacher`, `Class`: Resources
  - `TimeStructure`: Time configuration

- **`session_builder.py`**: Expands curriculum into sessions
  - Reads `session_groups` from input
  - Creates individual `Session` objects
  - Handles multi-slot sessions (labs, exams)

- **`context.py`**: Shared solver context
  - Holds all sessions, rooms, teachers, classes
  - Stores decision variables `x[session, day, slot, room]`
  - Provides helper methods to find variables
  - Collects penalty terms for soft constraints

- **`model_builder.py`**: Creates the CP-SAT model
  - `create_variables()`: Makes all decision variables
  - `apply_base_constraints()`: 4 mandatory rules
  - `apply_teacher_availability_domain_reduction()`: Blocks invalid teacher slots

- **`optimizer.py`**: Main solver orchestration
  - Parses request
  - Builds domain objects
  - Creates model and variables
  - Applies all constraints
  - Solves with OR-Tools
  - Returns timetable

### 📁 **Constraints (constraints/)**
All constraint implementations organized by scope:

**Base:**
- **`base.py`**: Abstract base class for all constraints
  - `apply()`: Must be implemented by each constraint
  - `add_soft_penalty()`: Helper for soft constraints

**Registry:**
- **`registry.py`**: Maps constraint names to classes
  - "teacher_lunch_break" → `B9TeacherLunch`
  - "class_lunch_break" → `E4ClassLunch`
  - etc.

**Room Constraints (a1-a6):**
- `a1_capacity`: Room must fit class size
- `a2_specialized`: Labs need lab rooms, not regular classrooms
- `a4_consistency`: Try to use same room for same subject
- `a5_room_changes`: Minimize room changes (soft)
- `a6_availability`: Room not available at certain times

**Teacher Constraints (b1-b11):**
- `b1_unavailability`: Teacher absent on certain days/slots
- `b2_soft_unavailability`: Prefer not to schedule (soft)
- `b3_preferences`: Teacher prefers certain slots (soft)
- `b4_free_half_days`: Teacher wants certain days off
- `b5_free_days`: Teacher wants certain days completely free
- `b6_max_working_half_days`: Limit work per half-day
- `b7_morning_afternoon`: Only morning or only afternoon
- `b8_max_slots`: Max sessions per day
- `b9_lunch`: Teacher must have lunch break
- `b10_max_gaps`: Minimize free time between classes (soft)
- `b11_max_presence`: Limit total time at school (soft)

**Subject Constraints (c1-c10):**
- `c1_c2_max_per_period`: Max subjects per slot
- `c3_incompatible`: Don't schedule math and PE back-to-back
- `c4_spacing`: Spread out same subject (e.g., daily math)
- `c5_consecutive`: Block same subject together
- `c6_cognitive`: Limit difficult subjects per day (soft)
- `c7_succession`: Prefer certain order (e.g., theory before lab)
- `c8_group_ordering`: Order class groups
- `c9_slot_preference`: Prefer certain slots (soft)
- `c10_weekly_volume`: Total hours per subject per week

**Class Constraints (e1-e7):**
- `e1_unavailability`: Class not available (trips, events)
- `e2_soft_unavailability`: Prefer not to schedule (soft)
- `e3_reserved_slot`: Assembly at specific time
- `e4_lunch`: Class must have lunch break
- `e5_max_slots`: Max sessions per day
- `e6_day_boundaries`: Class only available certain days
- `e7_max_gaps`: Minimize gaps in schedule (soft)

**Course Constraints (d2-d6):**
- `d2_period`: Schedule for specific week/month
- `d3_multi_teacher`: Course with multiple teachers
- `d4_group_alternation`: Alternate between groups
- `d6_alignment`: Align multiple classes (e.g., all 6A and 6B have Math same time)

### 📁 **Tests (tests/)**
- **`test_wave0.py`**: Basic functionality test
- **`test_wave1.py`**: Legacy format test (uniform slots)
- **`test_wave2.py`**: New format test (per-day schedules, multi-slot)

---

## How Constraints Work

### Constraint Lifecycle

1. **Registration**: Constraint class imported in `registry.py`
2. **Instantiation**: Registry creates one instance
3. **Application**: `apply(model, context, constraint_dto)` called
4. **Rule Creation**: Adds constraints to CP-SAT model
5. **Solving**: OR-Tools finds solution satisfying all rules

### Hard vs Soft Constraints

**Hard Constraint Example:**
```python
# Teacher cannot be in two places at once
model.add(sum(x[session1, day, slot, *]) + sum(x[session2, day, slot, *]) <= 1)
```
If violated → No solution possible

**Soft Constraint Example:**
```python
# Teacher prefers morning slots (soft)
morning_sessions = sum(x[*, day, slot, *] for slot in morning_slots)
violation = model.new_int_var(0, max_value, "pref_violation")
model.add(violation >= expected_morning - morning_sessions)
context.penalty_terms.append(weight * violation)
```
If violated → Add to penalty, minimize total penalty

### Constraint Implementation Template

```python
from constraints.base import BaseConstraint

class MyCustomConstraint(BaseConstraint):
    def apply(self, model, context, constraint):
        # Get parameters from constraint.payload
        target_slots = constraint.payload.get("slots", [])
        
        # Apply rule
        for session in context.sessions:
            if condition:
                model.add(rule)
```

---

## The Solving Algorithm (CP-SAT)

### What is CP-SAT?
**CP-SAT** = Constraint Programming - Satisfiability

It's a mathematical approach to find assignments that satisfy all constraints.

### How It Works

1. **Variables**: Each `x[session, day, slot, room]` is a boolean
2. **Domain**: Each variable can be 0 or 1
3. **Constraints**: Rules connecting variables
4. **Search**: Explore possible assignments
5. **Propagation**: Eliminate impossible combinations
6. **Optimization**: For soft constraints, minimize penalty

### Example Search

```
Initial: All variables unassigned

Step 1: Assign x[6A_MATH_0, MON, 1, R1] = 1
  → Propagate: No other session can have R1 at MON slot 1
  → Propagate: No other session for 6A at MON slot 1
  → Propagate: No other session for T1 at MON slot 1

Step 2: Assign x[6A_PHYS_0, MON, 0, LAB1] = 1
  → Propagate: No other session can have LAB1 at MON slot 0
  → Propagate: 6A has class at slot 0, so slot 1 is busy (multi-slot)
  → Conflict! 6A can't have class at slot 0 AND slot 1
  → Backtrack

Step 3: Try different assignment...

Final: All variables assigned, all constraints satisfied ✓
```

### Optimization

For soft constraints:
```python
# Objective: Minimize total penalty
penalty_terms = [
    weight1 * violation1,
    weight2 * violation2,
    weight3 * violation3
]
model.minimize(sum(penalty_terms))
```

Solver finds solution with lowest total penalty.

---

## Multi-Slot Sessions

### The Problem
A 2-slot lab starting at slot 1 occupies slots 1 AND 2.

### The Solution

**Variable Creation:**
```python
# Only create valid starting positions
x[6A_PHYS_LAB_0, MON, 0, LAB1] = 1  # Occupies 0,1
x[6A_PHYS_LAB_0, MON, 1, LAB1] = 1  # Occupies 1,2
x[6A_PHYS_LAB_0, MON, 2, LAB1] = 0  # INVALID: Would cross lunch
```

**Conflict Detection:**
```python
# For each slot, check all sessions that OCCUPY it
for slot_s in slots:
    vars_occupying = []
    for session in sessions:
        for start in valid_slots:
            # Does session starting at 'start' occupy slot_s?
            if not (start <= slot_s < start + session.slot_duration):
                continue
            vars_occupying.append(x[session, day, start, room])
    model.add(sum(vars_occupying) <= 1)
```

### Example

```
MON slots: [0, 1, 2, 3, 4, 5] (lunch after 3, so lunch = 4)

Session 6A_PHYS_LAB_0 (2 slots):
  - Can start at 0 → occupies [0, 1] ✓
  - Can start at 1 → occupies [1, 2] ✓
  - Can start at 2 → occupies [2, 3] ✓
  - Cannot start at 3 → would occupy [3, 4], crosses lunch ✗
  - Cannot start at 4 → lunch slot ✗
  - Cannot start at 5 → would occupy [5, 6], 6 doesn't exist ✗

If 6A_PHYS_LAB_0 starts at 1:
  - Occupies slots 1 and 2
  - No other session for 6A can occupy slot 1 or 2
  - No other session for T2 can occupy slot 1 or 2
  - LAB1 is busy at slots 1 and 2
```

---

## Testing Approach

### Wave 0: Basic Functionality
- Simple test with 1 class, 1 teacher, 1 room
- Verifies solver works at all

### Wave 1: Legacy Format
- Uniform slots across all days
- No multi-slot sessions
- Tests basic constraints

### Wave 2: New Format
- Per-day schedules (different slots per day)
- Multi-slot sessions (labs, exams)
- Lunch breaks
- Class availability restrictions

### Test Structure

```python
def test_wave2():
    # 1. Define test payload
    payload = {...}
    
    # 2. Send to server
    response = client.post("/solve", json=payload)
    result = response.json()
    
    # 3. Print results
    print(f"Status: {result['status']}")
    print(f"Sessions: {result['sessions_count']}")
    
    # 4. Verify constraints
    assert result['status'] == 'OPTIMAL'
    assert all_sessions_scheduled_correctly
    assert no_conflicts
```

---

## Summary

### System Flow (One Sentence)
The system receives school scheduling requirements, creates decision variables for all possible time/room combinations, applies constraints to ensure validity, uses Google's CP-SAT solver to find the best assignment, and returns a complete timetable.

### Key Components

| Component | Purpose |
|-----------|---------|
| **FastAPI Server** | HTTP endpoint for requests |
| **DTO** | Request/response data structures |
| **Session Builder** | Expands curriculum into sessions |
| **Context** | Shared solver state |
| **Model Builder** | Creates variables and constraints |
| **Constraints** | Rules for scheduling |
| **Optimizer** | Orchestrates solving process |
| **OR-Tools CP-SAT** | Finds optimal solution |

### Design Principles

1. **Modular**: Each constraint is independent
2. **Extensible**: Easy to add new constraints
3. **Flexible**: Support both hard and soft constraints
4. **Backward Compatible**: Legacy format still works
5. **Optimized**: Domain reduction reduces search space

### What Makes This System Special

✅ **Handles complex constraints**: Teachers, rooms, classes, subjects  
✅ **Multi-slot support**: Labs, exams, double periods  
✅ **Per-day schedules**: Different slots per day (e.g., half-day Wednesday)  
✅ **Soft constraints**: Optimize for preferences, not just feasibility  
✅ **Fast**: CP-SAT solver finds solutions quickly  
✅ **Extensible**: Add new constraint types easily  

---

## 🎓 Learning Resources

### To Modify the System:
1. **Add new constraint**: Create class in `constraints/`, import in `registry.py`
2. **Change data format**: Modify DTO in `dto/request.py`
3. **Adjust solver logic**: Update `optimizer.py` or `model_builder.py`

### To Test:
1. Run tests: `python solver/tests/test_wave2.py`
2. Start server: `python -m uvicorn solver.main:app --port 8000`
3. Send request: `curl -X POST http://localhost:8000/solve -d @payload.json`

### To Debug:
1. Check logs: Server logs show solver progress
2. Verify constraints: Add print statements in `apply()` methods
3. Test incrementally: Start with minimal constraints, add gradually

---

**End of Documentation**

This system is a powerful, flexible school timetable generator using constraint programming. It handles complex real-world scheduling requirements while remaining modular and extensible.