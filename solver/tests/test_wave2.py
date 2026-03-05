import httpx

WAVE2_PAYLOAD = {
  "config": {
    "time": {
      "days": ["MON", "TUE", "WED", "THU", "FRI"],
      "day_schedule": {
        "MON": {
          "slots": [
            {"index": 0, "start": "08:00", "duration_minutes": 50},
            {"index": 1, "start": "08:50", "duration_minutes": 50},
            {"index": 2, "start": "10:00", "duration_minutes": 60},
            {"index": 3, "start": "11:00", "duration_minutes": 60},
            {"index": 4, "start": "13:00", "duration_minutes": 50},
            {"index": 5, "start": "13:50", "duration_minutes": 50}
          ],
          "lunch_after_slot": 3
        },
        "TUE": {
          "slots": [
            {"index": 0, "start": "08:00", "duration_minutes": 50},
            {"index": 1, "start": "08:50", "duration_minutes": 50},
            {"index": 2, "start": "10:00", "duration_minutes": 60},
            {"index": 3, "start": "11:00", "duration_minutes": 60},
            {"index": 4, "start": "13:00", "duration_minutes": 50},
            {"index": 5, "start": "13:50", "duration_minutes": 50}
          ],
          "lunch_after_slot": 3
        },
        "WED": {
          "slots": [
            {"index": 0, "start": "08:00", "duration_minutes": 50},
            {"index": 1, "start": "08:50", "duration_minutes": 50},
            {"index": 2, "start": "10:00", "duration_minutes": 60},
            {"index": 3, "start": "11:00", "duration_minutes": 60}
          ],
          "lunch_after_slot": None
        },
        "THU": {
          "slots": [
            {"index": 0, "start": "08:00", "duration_minutes": 50},
            {"index": 1, "start": "08:50", "duration_minutes": 50},
            {"index": 2, "start": "10:00", "duration_minutes": 60},
            {"index": 3, "start": "11:00", "duration_minutes": 60},
            {"index": 4, "start": "13:00", "duration_minutes": 50},
            {"index": 5, "start": "13:50", "duration_minutes": 50}
          ],
          "lunch_after_slot": 3
        },
        "FRI": {
          "slots": [
            {"index": 0, "start": "08:00", "duration_minutes": 50},
            {"index": 1, "start": "08:50", "duration_minutes": 50},
            {"index": 2, "start": "10:00", "duration_minutes": 60},
            {"index": 3, "start": "11:00", "duration_minutes": 60}
          ],
          "lunch_after_slot": None
        }
      }
    },
    "rooms": [
      {"id": "R1", "capacity": 35, "type": "normal"},
      {"id": "LAB1", "capacity": 30, "type": "lab"}
    ],
    "teachers": [
      {"id": "T1", "name": "Math Teacher", "availability": {
        "MON": [0,1,2,3,4,5], "TUE": [0,1,2,3,4,5],
        "WED": [0,1,2,3], "THU": [0,1,2,3,4,5], "FRI": [0,1,2,3]
      }},
      {"id": "T2", "name": "Physics Teacher", "availability": {
        "MON": [0,1,2,3,4,5], "TUE": [0,1,2,3,4,5],
        "WED": [0,1,2,3], "THU": [0,1,2,3,4,5], "FRI": [0,1,2,3]
      }}
    ],
    "classes": [
      {
        "id": "6A",
        "size": 28,
        "available_days": ["MON", "TUE", "WED", "THU"],
        "subjects": [
          {
            "subject_id": "MATH",
            "teacher_ids": ["T1"],
            "session_groups": [
              {"count": 3, "slot_duration": 1, "allowed_room_types": ["normal"]}
            ]
          },
          {
            "subject_id": "PHYS_LAB",
            "teacher_ids": ["T2"],
            "session_groups": [
              {"count": 1, "slot_duration": 2, "allowed_room_types": ["lab"]},
              {"count": 1, "slot_duration": 1, "allowed_room_types": ["normal"]}
            ]
          }
        ]
      }
    ]
  },
  "constraints": [
    {"id": "cst_e4", "type": "class_lunch_break", "scope": "class", "priority": "hard", "weight": None, "payload": {"class_ids": "ALL", "lunch_slots": [4]}}
  ],
  "solver_config": {"max_time_seconds": 30, "seed": 42, "max_attempts": 3}
}

def test_wave2():
    client = httpx.Client(timeout=60.0)
    response = client.post("http://localhost:8000/solve", json=WAVE2_PAYLOAD, timeout=60.0)
    result = response.json()
    
    print("=" * 80)
    print("WAVE 2 TEST RESPONSE")
    print("=" * 80)
    print(response.text)
    print("=" * 80)
    
    print(f"\nStatus: {result['status']}")
    print(f"Sessions: {result['sessions_count']}")
    print(f"Score: {result['score']}")
    print(f"Solve time: {result['solve_time_seconds']:.2f}s")
    
    print("\nTimetable:")
    for session in result['timetable']:
        print(f"  {session['session_id']:15} | {session['day']} slot {session['slot']} | {session['subject_id']:10} | Teacher: {session['teacher_id']}  | Room: {session['room_id']}")
    
    # Verification
    timetable = result['timetable']
    math_sessions = [s for s in timetable if s['subject_id'] == 'MATH']
    phys_lab_sessions = [s for s in timetable if s['subject_id'] == 'PHYS_LAB']
    
    # Check for 2-slot PHYS_LAB (session_id contains '_0')
    phys_lab_2slot = [s for s in phys_lab_sessions if '_0' in s['session_id']]
    phys_lab_1slot = [s for s in phys_lab_sessions if '_1' in s['session_id']]
    
    print("\nVerification:")
    print(f"  - Total sessions: {result['sessions_count']} (expected: 5)")
    print(f"  - MATH sessions: {len(math_sessions)} (expected: 3)")
    print(f"  - PHYS_LAB sessions total: {len(phys_lab_sessions)} (expected: 2)")
    print(f"  - PHYS_LAB 2-slot session: {len(phys_lab_2slot)} (expected: 1)")
    print(f"  - PHYS_LAB 1-slot session: {len(phys_lab_1slot)} (expected: 1)")
    
    # Check no sessions on FRI
    fri_sessions = [s for s in timetable if s['day'] == 'FRI']
    print(f"  - Sessions on FRI: {len(fri_sessions)} (expected: 0)")
    
    # Check no sessions at slot 4 on days that have lunch
    slot4_mon_tue_thu = [s for s in timetable if s['slot'] == 4 and s['day'] in ['MON', 'TUE', 'THU']]
    print(f"  - Sessions at slot 4 on MON/TUE/THU: {len(slot4_mon_tue_thu)} (expected: 0)")
    
    # Check WED has max 4 slots (no slot 4 or 5)
    wed_slots = [s['slot'] for s in timetable if s['day'] == 'WED']
    wed_max_slot = max(wed_slots) if wed_slots else -1
    print(f"  - WED max slot: {wed_max_slot} (expected: <= 3)")
    
    # Check 2-slot PHYS_LAB doesn't cross lunch
    if phys_lab_2slot:
        lab = phys_lab_2slot[0]
        day = lab['day']
        slot = lab['slot']
        block = [slot, slot + 1]
        
        # Get lunch slot for that day
        lunch = 4 if day in ['MON', 'TUE', 'THU'] else None
        crosses_lunch = lunch is not None and lunch in block
        print(f"  - 2-slot PHYS_LAB crosses lunch: {crosses_lunch} (expected: False)")
        
        # Check both slots are valid for that day
        valid_slots = [0, 1, 2, 3, 4, 5] if day in ['MON', 'TUE', 'THU'] else [0, 1, 2, 3]
        block_valid = all(s in valid_slots for s in block)
        print(f"  - 2-slot PHYS_LAB both slots valid on {day}: {block_valid} (expected: True)")

if __name__ == "__main__":
    test_wave2()