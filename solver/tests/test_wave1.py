import httpx

WAVE1_PAYLOAD = {
  "config": {
    "time": { "days": ["MON","TUE","WED","THU","FRI"], "slots_per_day": 6, "lunch_slot": 3 },
    "rooms": [
      { "id": "R1", "capacity": 35, "type": "normal" },
      { "id": "LAB1", "capacity": 30, "type": "lab" },
      { "id": "GYM1", "capacity": 60, "type": "gym" }
    ],
    "teachers": [
      { "id": "T1", "name": "Math Teacher", "availability": { "MON": [0,1,2,4,5], "TUE": [0,1,2,3,4,5], "WED": [0,1,2,3,4,5], "THU": [0,1,2,3,4,5], "FRI": [0,1,2,3,4,5] } },
      { "id": "T2", "name": "Physics Teacher", "availability": { "MON": [0,1,2,3,4,5], "TUE": [0,1,2,3,4,5], "WED": [0,1,2,3,4,5], "THU": [0,1,2,3,4,5], "FRI": [0,1,2,3,4,5] } },
      { "id": "T3", "name": "PE Teacher", "availability": { "MON": [0,1,2,3,4,5], "TUE": [0,1,2,3,4,5], "WED": [0,1,2,3,4,5], "THU": [0,1,2,3,4,5], "FRI": [0,1,2,3,4,5] } }
    ],
    "classes": [
      { "id": "6A", "size": 28, "subjects": [
        { "subject_id": "MATH", "slots_per_week": 4, "teacher_ids": ["T1"], "allowed_room_types": ["normal"], "max_consecutive_slots": 1 },
        { "subject_id": "PHYS", "slots_per_week": 2, "teacher_ids": ["T2"], "allowed_room_types": ["lab"], "max_consecutive_slots": 2 },
        { "subject_id": "PE", "slots_per_week": 2, "teacher_ids": ["T3"], "allowed_room_types": ["gym"], "max_consecutive_slots": 1 }
      ]}
    ]
  },
  "constraints": [
    { "id": "cst_c10", "type": "subject_weekly_volume", "scope": "subject", "priority": "hard", "weight": None, "payload": {} },
    { "id": "cst_e4", "type": "class_lunch_break", "scope": "class", "priority": "hard", "weight": None, "payload": { "class_ids": "ALL", "lunch_slots": [3] } },
    { "id": "cst_b9", "type": "teacher_lunch_break", "scope": "teacher", "priority": "hard", "weight": None, "payload": { "teacher_ids": "ALL", "lunch_slots": [3] } },
    { "id": "cst_b8", "type": "teacher_max_slots_per_day", "scope": "teacher", "priority": "hard", "weight": None, "payload": { "teacher_ids": "ALL", "max_slots": 4, "period": "day" } },
    { "id": "cst_a2", "type": "specialized_classrooms", "scope": "subject", "priority": "hard", "weight": None, "payload": { "type_value": { "lab": ["PHYS"], "gym": ["PE"] } } },
    { "id": "cst_e6", "type": "class_day_boundaries", "scope": "class", "priority": "hard", "weight": None, "payload": { "class_ids": "ALL", "start_slot": 0, "end_slot": 5 } },
    { "id": "cst_b10", "type": "teacher_maximum_gap_slots", "scope": "teacher", "priority": "soft", "weight": 15, "payload": { "teacher_ids": "ALL", "max_gaps": 1 } },
    { "id": "cst_e7", "type": "class_maximum_gap_slots", "scope": "class", "priority": "soft", "weight": 12, "payload": { "class_ids": "ALL", "max_gaps": 0 } }
  ],
  "solver_config": { "max_time_seconds": 30, "seed": 42, "max_attempts": 3 }
}

def test_wave1():
    client = httpx.Client(timeout=60.0)
    response = client.post("http://localhost:8000/solve", json=WAVE1_PAYLOAD, timeout=60.0)
    result = response.json()
    
    print("=" * 80)
    print("WAVE 1 TEST RESPONSE")
    print("=" * 80)
    print(response.text)
    print("=" * 80)
    
    print(f"\nStatus: {result['status']}")
    print(f"Sessions: {result['sessions_count']}")
    print(f"Score: {result['score']}")
    print(f"Solve time: {result['solve_time_seconds']:.2f}s")
    
    print("\nTimetable:")
    for session in result['timetable']:
        print(f"  {session['session_id']:15} | {session['day']} slot {session['slot']} | {session['subject_id']:4} | Teacher: {session['teacher_id']}  | Room: {session['room_id']}")
    
    # Verification
    timetable = result['timetable']
    math_sessions = [s for s in timetable if s['subject_id'] == 'MATH']
    phys_sessions = [s for s in timetable if s['subject_id'] == 'PHYS']
    pe_sessions = [s for s in timetable if s['subject_id'] == 'PE']
    slot3_sessions = [s for s in timetable if s['slot'] == 3]
    
    print("\nVerification:")
    print(f"  - Total sessions: {result['sessions_count']} (expected: 8)")
    print(f"  - MATH sessions: {len(math_sessions)} (expected: 4)")
    print(f"  - PHYS sessions: {len(phys_sessions)} (expected: 2)")
    print(f"  - PE sessions: {len(pe_sessions)} (expected: 2)")
    print(f"  - Sessions at slot 3: {len(slot3_sessions)} (expected: 0)")
    print(f"  - All PHYS in LAB1: {all(s['room_id'] == 'LAB1' for s in phys_sessions)}")
    print(f"  - All PE in GYM1: {all(s['room_id'] == 'GYM1' for s in pe_sessions)}")
    print(f"  - All MATH in R1: {all(s['room_id'] == 'R1' for s in math_sessions)}")
    print(f"  - T1 never at MON slot 3: {not any(s['day'] == 'MON' and s['slot'] == 3 and s['teacher_id'] == 'T1' for s in timetable)}")
    
    # Check T1 max 4 sessions per day
    t1_sessions = [s for s in timetable if s['teacher_id'] == 'T1']
    t1_per_day = {}
    for s in t1_sessions:
        t1_per_day.setdefault(s['day'], []).append(s)
    t1_max = max(len(v) for v in t1_per_day.values()) if t1_per_day else 0
    print(f"  - T1 max sessions per day: {t1_max} (expected: <= 4)")

if __name__ == "__main__":
    test_wave1()