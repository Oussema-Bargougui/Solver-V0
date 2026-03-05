# constraints/registry.py
from constraints.base import BaseConstraint

# Room constraints
from constraints.rooms.a1_capacity import A1Capacity
from constraints.rooms.a2_specialized import A2SpecializedRooms
from constraints.rooms.a4_consistency import A4RoomConsistency
from constraints.rooms.a5_room_changes import A5MinimizeRoomChanges
from constraints.rooms.a6_availability import A6RoomAvailability

# Teacher constraints
from constraints.teachers.b1_unavailability import B1TeacherUnavailability
from constraints.teachers.b2_soft_unavailability import B2SoftUnavailability
from constraints.teachers.b3_preferences import B3TeacherPreferences
from constraints.teachers.b4_free_half_days import B4FreeHalfDays
from constraints.teachers.b5_free_days import B5FreeDays
from constraints.teachers.b6_max_working_half_days import B6MaxWorkingHalfDays
from constraints.teachers.b7_morning_afternoon import B7MorningAfternoonOnly
from constraints.teachers.b8_max_slots import B8MaxSlotsPerDay
from constraints.teachers.b9_lunch import B9TeacherLunch
from constraints.teachers.b10_max_gaps import B10TeacherMaxGaps
from constraints.teachers.b11_max_presence import B11MaxPresence

# Subject constraints
from constraints.subjects.c1_c2_max_per_period import C1C2MaxPerPeriod
from constraints.subjects.c3_incompatible import C3IncompatibleSubjects
from constraints.subjects.c4_spacing import C4SubjectSpacing
from constraints.subjects.c5_consecutive import C5ConsecutiveBlock
from constraints.subjects.c6_cognitive import C6CognitiveWeight
from constraints.subjects.c7_succession import C7SubjectSuccession
from constraints.subjects.c8_group_ordering import C8GroupOrdering
from constraints.subjects.c9_slot_preference import C9SlotPreference
from constraints.subjects.c10_weekly_volume import C10WeeklyVolume

# Class constraints
from constraints.classes.e1_unavailability import E1ClassUnavailability
from constraints.classes.e2_soft_unavailability import E2SoftUnavailability
from constraints.classes.e3_reserved_slot import E3ReservedSlot
from constraints.classes.e4_lunch import E4ClassLunch
from constraints.classes.e5_max_slots import E5ClassMaxSlots
from constraints.classes.e6_day_boundaries import E6DayBoundaries
from constraints.classes.e7_max_gaps import E7ClassMaxGaps

# Course constraints
from constraints.courses.d2_period import D2SchedulePeriod
from constraints.courses.d3_multi_teacher import D3MultiTeacher
from constraints.courses.d4_group_alternation import D4GroupAlternation
from constraints.courses.d6_alignment import D6SubjectAlignment


CONSTRAINT_REGISTRY: dict[str, BaseConstraint] = {
    # ── ROOM CONSTRAINTS ──────────────────────────────────────────────────
    "classrooms_capacity":              A1Capacity(),
    "specialized_classrooms":          A2SpecializedRooms(),
    "classroom_consistency":           A4RoomConsistency(),
    "minimize_classroom_changes":      A5MinimizeRoomChanges(),
    "classrooms_availability":         A6RoomAvailability(),

    # ── TEACHER CONSTRAINTS ───────────────────────────────────────────────
    "teacher_availability":            B1TeacherUnavailability(),
    "teacher_soft_availability":       B2SoftUnavailability(),
    "teacher_preferences":             B3TeacherPreferences(),
    "teacher_free_half_days":          B4FreeHalfDays(),
    "teacher_free_days":               B5FreeDays(),
    "teacher_max_working_half_days":   B6MaxWorkingHalfDays(),
    "teacher_morning_afternoon_only":  B7MorningAfternoonOnly(),
    "teacher_max_slots_per_day":       B8MaxSlotsPerDay(),
    "teacher_lunch_break":             B9TeacherLunch(),
    "teacher_maximum_gap_slots":       B10TeacherMaxGaps(),
    "teacher_max_presence":            B11MaxPresence(),

    # ── SUBJECT CONSTRAINTS ───────────────────────────────────────────────
    "subject_max_sessions_per_period": C1C2MaxPerPeriod(),
    "subject_max_hours_per_period":    C1C2MaxPerPeriod(),
    "incompatible_subjects":           C3IncompatibleSubjects(),
    "subject_spacing":                 C4SubjectSpacing(),
    "subject_consecutive_block":       C5ConsecutiveBlock(),
    "cognitive_weight_limit":          C6CognitiveWeight(),
    "subject_succession":              C7SubjectSuccession(),
    "group_session_ordering":          C8GroupOrdering(),
    "subject_slot_preference":         C9SlotPreference(),
    "subject_weekly_volume":           C10WeeklyVolume(),

    # ── CLASS CONSTRAINTS ─────────────────────────────────────────────────
    "class_availability":              E1ClassUnavailability(),
    "class_soft_availability":         E2SoftUnavailability(),
    "class_reserved_slot":             E3ReservedSlot(),
    "class_lunch_break":               E4ClassLunch(),
    "class_max_slots_per_period":      E5ClassMaxSlots(),
    "class_day_boundaries":            E6DayBoundaries(),
    "class_maximum_gap_slots":         E7ClassMaxGaps(),

    # ── COURSE CONSTRAINTS ────────────────────────────────────────────────
    "schedule_period":                 D2SchedulePeriod(),
    "multi_teacher_course":            D3MultiTeacher(),
    "group_alternation":               D4GroupAlternation(),
    "subject_alignment":               D6SubjectAlignment(),
}