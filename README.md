# Smart Calendar Solver

A powerful constraint-based school timetable generator using Google OR-Tools CP-SAT solver. Automatically schedules classes, teachers, and rooms while respecting complex constraints.

## 📋 Table of Contents

- [Features](#features)
- [Quick Start](#quick-start)
- [Installation](#installation)
- [Running the Project](#running-the-project)
- [System Workflow](#system-workflow)
- [Project Structure](#project-structure)
- [API Documentation](#api-documentation)
- [Testing](#testing)
- [Example Usage](#example-usage)
- [Constraints](#constraints)
- [Configuration](#configuration)

---

## ✨ Features

- ✅ **Automatic Scheduling**: Generate complete timetables for schools
- ✅ **Multi-Slot Sessions**: Support for labs (2-slot), exams (3-slot), etc.
- ✅ **39 Constraints**: Room, teacher, subject, class, and course constraints
- ✅ **Per-Day Schedules**: Different slots per day (e.g., half-day Wednesday)
- ✅ **Soft Constraints**: Optimize for preferences, not just feasibility
- ✅ **Real-Time Solving**: Fast CP-SAT solver (seconds, not hours)
- ✅ **REST API**: Easy integration with any frontend
- ✅ **Backward Compatible**: Supports both legacy and new formats

---

## 🚀 Quick Start

```bash
# 1. Install dependencies
uv sync

# 2. Activate virtual environment
source .venv/bin/activate  # Linux/Mac
# or
.venv\Scripts\activate  # Windows

# 3. Start the server
python -m uvicorn solver.main:app --reload --port 8000

# 4. Test the API
curl http://localhost:8000/health
```

---

## 📦 Installation

### Prerequisites

- Python 3.10 or higher
- [uv](https://github.com/astral-sh/uv) package manager (recommended) or pip
- 4GB RAM minimum (for large timetables)

### Step 1: Clone the Repository

```bash
git clone <repository-url>
cd SC-Solver
```

### Step 2: Install Dependencies

**Using UV (Recommended):**
```bash
uv sync
```

**Using PIP:**
```bash
pip install -r requirements.txt
```

### Step 3: Verify Installation

```bash
python -c "import ortools; print('OR-Tools installed successfully')"
```

---

## 🏃 Running the Project

### Development Server

```bash
# Start with auto-reload (recommended for development)
python -m uvicorn solver.main:app --reload --host 0.0.0.0 --port 8000
```

### Production Server

```bash
# Start without reload
python -m uvicorn solver.main:app --host 0.0.0.0 --port 8000 --workers 4
```

### Check Server Status

```bash
# Health check
curl http://localhost:8000/health

# Expected response:
# {"status": "healthy", "version": "3.0.0", "constraints_registered": 39}
```

---

## 🔄 System Workflow

### High-Level Flow

```
┌─────────────────┐
│   User Input   │  (classes, teachers, rooms, constraints)
└────────┬────────┘
         │
         ▼
┌─────────────────────────────────────┐
│   FastAPI Server (main.py)     │
│   Endpoint: POST /solve          │
└────────┬────────────────────────┘
         │
         ▼
┌─────────────────────────────────────┐
│   1. Parse Request             │
│   2. Expand Sessions           │  (curriculum → sessions)
│   3. Create Variables          │  (x[session, day, slot, room])
│   4. Apply Constraints         │  (4 mandatory + user constraints)
│   5. Solve with OR-Tools       │  (CP-SAT algorithm)
│   6. Extract Timetable         │
└────────┬────────────────────────┘
         │
         ▼
┌─────────────────────────────────────┐
│   JSON Response                │
│   {                         │
│     status: "OPTIMAL",         │
│     timetable: [...],           │
│     score: 0.0                │
│   }                          │
└─────────────────────────────────────┘
```

### Detailed Workflow

#### 1. User Sends Request

User provides:
- **Time Configuration**: Days, slots, lunch breaks
- **Resources**: Rooms, teachers, classes
- **Subjects**: What subjects each class needs
- **Constraints**: Rules to follow

#### 2. Server Receives Request

FastAPI validates the JSON format and passes to `solve()` function.

#### 3. Build Domain Objects

Convert JSON to Python objects:
- `TimeStructure`: Days, slots, lunch
- `Room`, `Teacher`, `Class`: Resources
- **`Session` objects**: One per class period

**Example:**
```python
# Input: Class 6A needs 4 Math sessions
# Output: Creates 4 Session objects
Session(id="6A_MATH_0", class_id="6A", subject_id="MATH", ...)
Session(id="6A_MATH_1", class_id="6A", subject_id="MATH", ...)
Session(id="6A_MATH_2", class_id="6A", subject_id="MATH", ...)
Session(id="6A_MATH_3", class_id="6A", subject_id="MATH", ...)
```

#### 4. Create Decision Variables

For each session, for each day, for each slot, for each valid room:
- Create variable `x[session_id, day, slot, room_id]`
- Can be `0` (not scheduled here) or `1` (scheduled here)

**Example:**
```python
# For session 6A_MATH_0:
x[6A_MATH_0, MON, 0, R1] = BoolVar()
x[6A_MATH_0, MON, 1, R1] = BoolVar()
x[6A_MATH_0, MON, 2, R1] = BoolVar()
...
```

**Domain Reduction (Optimization):**
Only create variables for VALID combinations:
- Room type matches session requirements
- Room capacity ≥ class size
- All slots valid for that day
- Multi-slot blocks don't cross lunch

#### 5. Apply Constraints

##### 4 Mandatory (Always Applied):

1. **Each session assigned exactly once:**
   ```python
   sum(x[session, *, *, *]) == 1
   ```

2. **No teacher double-booking:**
   ```python
   # For each teacher, day, slot:
   # At most 1 session that OCCUPIES this slot
   sum(x[*, day, slot, *]) <= 1
   ```

3. **No class double-booking:**
   ```python
   # Same logic as teacher
   ```

4. **No room double-booking:**
   ```python
   # Same logic as teacher
   ```

##### User-Selected Constraints:

User selects from 39 constraints (hard or soft):
- Teacher preferences, availability
- Room types, capacity
- Subject spacing, ordering
- Class limits, boundaries
- And more...

#### 6. Solve with OR-Tools CP-SAT

```python
solver = cp_model.CpSolver()
solver.parameters.max_time_in_seconds = 30
status = solver.solve(model)
```

**CP-SAT** (Constraint Programming - Satisfiability):
- Google's powerful solver
- Finds 0/1 assignments for all variables
- Satisfies all constraints
- Minimizes penalty (soft constraints)

**Possible Results:**
- `OPTIMAL`: Best possible solution
- `FEASIBLE`: Good solution, might not be best
- `INFEASIBLE`: Impossible to satisfy constraints
- `TIMEOUT`: No solution in time limit

#### 7. Extract and Return Timetable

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

---

## 📁 Project Structure

```
SC-Solver/
├── README.md                          # This file
├── pyproject.toml                      # Project configuration
├── .python-version                     # Python version pin
├── uv.lock                           # UV lock file
│
├── solver/
│   ├── __init__.py
│   ├── main.py                         # FastAPI application & endpoints
│   │
│   ├── core/                           # Core solver logic
│   │   ├── __init__.py
│   │   ├── domain.py                   # Data structures (Session, Room, Teacher, Class)
│   │   ├── context.py                  # Shared solver context
│   │   ├── session_builder.py          # Expand curriculum into sessions
│   │   ├── model_builder.py            # Create variables & constraints
│   │   └── optimizer.py               # Main solver orchestration
│   │
│   ├── dto/                            # Data Transfer Objects
│   │   ├── __init__.py
│   │   ├── request.py                 # Request schemas
│   │   └── response.py                # Response schemas
│   │
│   ├── constraints/                     # All constraint implementations
│   │   ├── __init__.py
│   │   ├── base.py                    # Base constraint class
│   │   ├── registry.py                # Constraint registry (39 constraints)
│   │   │
│   │   ├── rooms/                     # Room constraints (A1-A6)
│   │   │   ├── a1_capacity.py
│   │   │   ├── a2_specialized.py
│   │   │   ├── a4_consistency.py
│   │   │   ├── a5_room_changes.py
│   │   │   └── a6_availability.py
│   │   │
│   │   ├── teachers/                  # Teacher constraints (B1-B11)
│   │   │   ├── b1_unavailability.py
│   │   │   ├── b2_soft_unavailability.py
│   │   │   ├── b3_preferences.py
│   │   │   ├── b4_free_half_days.py
│   │   │   ├── b5_free_days.py
│   │   │   ├── b6_max_working_half_days.py
│   │   │   ├── b7_morning_afternoon.py
│   │   │   ├── b8_max_slots.py
│   │   │   ├── b9_lunch.py
│   │   │   ├── b10_max_gaps.py
│   │   │   └── b11_max_presence.py
│   │   │
│   │   ├── subjects/                  # Subject constraints (C1-C10)
│   │   │   ├── c1_c2_max_per_period.py
│   │   │   ├── c3_incompatible.py
│   │   │   ├── c4_spacing.py
│   │   │   ├── c5_consecutive.py
│   │   │   ├── c6_cognitive.py
│   │   │   ├── c7_succession.py
│   │   │   ├── c8_group_ordering.py
│   │   │   ├── c9_slot_preference.py
│   │   │   └── c10_weekly_volume.py
│   │   │
│   │   ├── classes/                   # Class constraints (E1-E7)
│   │   │   ├── e1_unavailability.py
│   │   │   ├── e2_soft_unavailability.py
│   │   │   ├── e3_reserved_slot.py
│   │   │   ├── e4_lunch.py
│   │   │   ├── e5_max_slots.py
│   │   │   ├── e6_day_boundaries.py
│   │   │   └── e7_max_gaps.py
│   │   │
│   │   └── courses/                   # Course constraints (D2-D6)
│   │       ├── d2_period.py
│   │       ├── d3_multi_teacher.py
│   │       ├── d4_group_alternation.py
│   │       └── d6_alignment.py
│   │
│   └── tests/                          # Test files
│       ├── __init__.py
│       ├── test_wave0.py               # Basic functionality
│       ├── test_wave1.py               # Legacy format
│       └── test_wave2.py               # New format (multi-slot)
```

---

## 📡 API Documentation

### Endpoints

#### `GET /health`

Check if server is running.

**Response:**
```json
{
  "status": "healthy",
  "version": "3.0.0",
  "constraints_registered": 39
}
```

#### `POST /solve`

Generate a timetable.

**Request:** See [Example Usage](#example-usage)

**Response:**
```json
{
  "status": "OPTIMAL",
  "timetable": [
    {
      "session_id": "6A_MATH_0",
      "class_id": "6A",
      "subject_id": "MATH",
      "teacher_id": "T1",
      "room_id": "R1",
      "day": "MON",
      "slot": 1
    }
  ],
  "score": 0.0,
  "solve_time_seconds": 0.03,
  "violations": [],
  "sessions_count": 8,
  "message": null
}
```

**Status Values:**
- `OPTIMAL`: Best possible solution found
- `FEASIBLE`: Good solution, but might not be best
- `INFEASIBLE`: Impossible to satisfy constraints
- `TIMEOUT`: No solution within time limit
- `ERROR`: System error (check message)

---

## 🧪 Testing

### Run Test Waves

```bash
# Test 0: Basic functionality
python solver/tests/test_wave0.py

# Test 1: Legacy format (uniform slots)
python solver/tests/test_wave1.py

# Test 2: New format (per-day schedules, multi-slot)
python solver/tests/test_wave2.py
```

### Test with cURL

```bash
# Send a test request
curl -X POST http://localhost:8000/solve \
  -H "Content-Type: application/json" \
  -d @test_payload.json

# Save response
curl -X POST http://localhost:8000/solve \
  -H "Content-Type: application/json" \
  -d @test_payload.json \
  -o response.json
```

### Test with Python

```python
import requests

response = requests.post(
    "http://localhost:8000/solve",
    json=payload
)

result = response.json()
print(f"Status: {result['status']}")
print(f"Sessions: {result['sessions_count']}")
print(f"Time: {result['solve_time_seconds']}s")
```

---

## 💡 Example Usage

### Simple Request

```bash
curl -X POST http://localhost:8000/solve \
  -H "Content-Type: application/json" \
  -d '{
    "config": {
      "time": {
        "days": ["MON", "TUE"],
        "slots_per_day": 4,
        "lunch_slot": 2
      },
      "rooms": [
        {"id": "R1", "capacity": 30, "type": "normal"}
      ],
      "teachers": [
        {
          "id": "T1",
          "name": "Math Teacher",
          "availability": {
            "MON": [0, 1, 2, 3],
            "TUE": [0, 1, 2, 3]
          }
        }
      ],
      "classes": [
        {
          "id": "6A",
          "size": 25,
          "subjects": [
            {
              "subject_id": "MATH",
              "teacher_ids": ["T1"],
              "session_groups": [
                {"count": 4, "slot_duration": 1, "allowed_room_types": ["normal"]}
              ]
            }
          }
        }
      ]
    },
    "constraints": [],
    "solver_config": {
      "max_time_seconds": 10,
      "seed": 42
    }
  }'
```

### Complex Request

See [SYSTEM_EXPLANATION.md](SYSTEM_EXPLANATION.md) for a comprehensive example with 20+ constraints.

---

## ⚙️ Constraints

### Available Constraints (39 total)

#### Room Constraints (A1-A6)
- `classrooms_capacity` - Room must fit class size (hard)
- `specialized_classrooms` - Labs need lab rooms (hard)
- `classroom_consistency` - Same room for same subject (soft)
- `minimize_classroom_changes` - Minimize room changes (soft)
- `classrooms_availability` - Room unavailable at times (hard)

#### Teacher Constraints (B1-B11)
- `teacher_availability` - Teacher unavailable at times (hard)
- `teacher_soft_availability` - Prefer not to schedule (soft)
- `teacher_preferences` - Teacher prefers slots (soft)
- `teacher_free_half_days` - Teacher wants half-days off (hard)
- `teacher_free_days` - Teacher wants full days off (hard)
- `teacher_max_working_half_days` - Limit work per half-day (hard)
- `teacher_morning_afternoon_only` - Only morning or afternoon (hard)
- `teacher_max_slots_per_day` - Max sessions per day (hard)
- `teacher_lunch_break` - Teacher must have lunch (hard)
- `teacher_maximum_gap_slots` - Minimize gaps (soft)
- `teacher_max_presence` - Limit total time (soft)

#### Subject Constraints (C1-C10)
- `subject_max_sessions_per_period` - Max subjects per slot (hard)
- `subject_max_hours_per_period` - Max hours per slot (hard)
- `incompatible_subjects` - Don't schedule back-to-back (hard)
- `subject_spacing` - Spread out same subject (soft)
- `subject_consecutive_block` - Group same subject (soft)
- `cognitive_weight_limit` - Limit difficult subjects (soft)
- `subject_succession` - Order subjects (soft)
- `group_session_ordering` - Order class groups (soft)
- `subject_slot_preference` - Prefer specific slots (soft)
- `subject_weekly_volume` - Total hours per subject (hard)

#### Class Constraints (E1-E7)
- `class_availability` - Class unavailable at times (hard)
- `class_soft_availability` - Prefer not to schedule (soft)
- `class_reserved_slot` - Assembly at specific time (hard)
- `class_lunch_break` - Class must have lunch (hard)
- `class_max_slots_per_period` - Max sessions per day (hard)
- `class_day_boundaries` - Only available certain days (hard)
- `class_maximum_gap_slots` - Minimize gaps (soft)

#### Course Constraints (D2-D6)
- `schedule_period` - Schedule for specific week/month (hard)
- `multi_teacher_course` - Course with multiple teachers (hard)
- `group_alternation` - Alternate between groups (hard)
- `subject_alignment` - Align multiple classes (hard)

### Hard vs Soft Constraints

**Hard Constraints:**
- MUST be satisfied
- If violated → Schedule is invalid
- Example: "No teacher in two places at once"

**Soft Constraints:**
- Try to satisfy, but not required
- If violated → Add penalty, minimize total
- Example: "Teacher prefers morning slots"

---

## 🎛️ Configuration

### Solver Config

```json
{
  "max_time_seconds": 30,      // Stop after 30 seconds
  "seed": 42,                 // Reproducible results
  "max_attempts": 3             // Retry 3 times if needed
}
```

### Time Config

```json
{
  "days": ["MON", "TUE", "WED", "THU", "FRI"],
  "day_schedule": {
    "MON": {
      "slots": [
        {"index": 0, "start": "08:00", "duration_minutes": 50},
        {"index": 1, "start": "08:50", "duration_minutes": 50}
      ],
      "lunch_after_slot": 3
    }
  }
}
```

### Session Groups

```json
{
  "subject_id": "MATH",
  "teacher_ids": ["T1"],
  "session_groups": [
    {
      "count": 4,                      // 4 sessions
      "slot_duration": 1,               // 1 slot each
      "allowed_room_types": ["normal"]   // Normal classrooms
    },
    {
      "count": 1,                      // 1 session
      "slot_duration": 2,               // 2 slots (lab)
      "allowed_room_types": ["lab"]      // Lab room only
    }
  ]
}
```

---

## 📚 Additional Documentation

- **[SYSTEM_EXPLANATION.md](SYSTEM_EXPLANATION.md)** - Complete system explanation from A to Z
- **[SOLVER_IMPLEMENTATION_GUIDE.md](SOLVER_IMPLEMENTATION_GUIDE.md)** - Implementation guide

---

## 🐛 Troubleshooting

### Common Issues

**Issue: "Session has no valid room/slot combinations"**
- **Cause**: Class size > room capacity or room type mismatch
- **Fix**: Increase room capacity or add correct room types

**Issue: "No solution within time limit"**
- **Cause**: Too many constraints or unrealistic requirements
- **Fix**: Increase `max_time_seconds` or relax some constraints

**Issue: "INFEASIBLE" status**
- **Cause**: Impossible to satisfy all constraints
- **Fix**: Remove or relax some constraints

**Issue: Server won't start**
- **Cause**: Port 8000 already in use
- **Fix**: Use different port: `--port 8001`

---

## 🤝 Contributing

Contributions welcome! Please:

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

---

## 📄 License

[Add your license here]

---

## 📧 Support

For questions or issues:
- Create an issue on GitHub
- Email: [your email]
- Check documentation: [SYSTEM_EXPLANATION.md](SYSTEM_EXPLANATION.md)

---

**Built with ❤️ using Google OR-Tools CP-SAT**