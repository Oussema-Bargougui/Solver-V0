import json
import httpx

WAVE0_PAYLOAD = {
  "config": {
    "time": { "days": ["MON","TUE","WED","THU","FRI"], "slots_per_day": 6, "lunch_slot": 3 },
    "rooms": [
      { "id": "R1", "capacity": 35, "type": "normal" },
      { "id": "LAB1", "capacity": 30, "type": "lab" }
    ],
    "teachers": [
      { "id": "T1", "name": "Dupont", "availability": { "MON": [0,1,2,4,5], "TUE": [0,1,2,3,4,5], "WED": [0,1,2,3,4,5], "THU": [0,1,2,3,4,5], "FRI": [0,1,2,3,4,5] } },
      { "id": "T2", "name": "Martin", "availability": { "MON": [0,1,2,3,4,5], "TUE": [0,1,2,3,4,5], "WED": [0,1,2,3,4,5], "THU": [0,1,2,3,4,5], "FRI": [0,1,2,3,4,5] } }
    ],
    "classes": [
      { "id": "6A", "size": 28, "subjects": [
        { "subject_id": "MATH", "slots_per_week": 4, "teacher_ids": ["T1"], "allowed_room_types": ["normal"], "max_consecutive_slots": 1 },
        { "subject_id": "PHYS", "slots_per_week": 2, "teacher_ids": ["T2"], "allowed_room_types": ["lab"], "max_consecutive_slots": 1 }
      ]}
    ]
  },
  "constraints": [],
  "solver_config": { "max_time_seconds": 30, "seed": 42, "max_attempts": 3 }
}

def test_wave0():
    with httpx.Client() as client:
        response = client.post("http://localhost:8000/solve", json=WAVE0_PAYLOAD, timeout=60.0)
        print("=" * 80)
        print("WAVE 0 TEST RESPONSE")
        print("=" * 80)
        print(json.dumps(response.json(), indent=2))
        print("=" * 80)
        
        result = response.json()
        print(f"\nStatus: {result['status']}")
        print(f"Sessions: {result['sessions_count']}")
        print(f"Score: {result['score']}")
        print(f"Solve time: {result['solve_time_seconds']:.2f}s")
        
        if result['status'] == 'OPTIMAL':
            print("\nTimetable:")
            for sess in result['timetable']:
                print(f"  {sess['session_id']:15} | {sess['day']:3} slot {sess['slot']} | {sess['subject_id']:4} | Teacher: {sess['teacher_id']:3} | Room: {sess['room_id']}")
        
        # Verify constraints
        print("\nVerification:")
        print(f"  - Total sessions: {result['sessions_count']} (expected: 6)")
        print(f"  - All MATH in R1: {all(s['room_id'] == 'R1' for s in result['timetable'] if s['subject_id'] == 'MATH')}")
        print(f"  - All PHYS in LAB1: {all(s['room_id'] == 'LAB1' for s in result['timetable'] if s['subject_id'] == 'PHYS')}")
        print(f"  - T1 never at MON slot 3: {all(not (s['teacher_id'] == 'T1' and s['day'] == 'MON' and s['slot'] == 3) for s in result['timetable'])}")

if __name__ == "__main__":
    test_wave0()