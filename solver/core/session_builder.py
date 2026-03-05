from typing import List
from dto.request import SolverRequest, ConfigDTO
from core.domain import Session


def expand_sessions(config: ConfigDTO) -> List[Session]:
    """
    Expand curriculum into individual schedulable sessions.
    Supports session_groups for mixed session types (e.g., 1 lab of 2 slots + 2 theory of 1 slot).
    """
    sessions: List[Session] = []
    for cls in config.classes:
        for subject in cls.subjects:
            groups = subject.get_session_groups()
            group_idx = 0
            for group in groups:
                for i in range(group.count):
                    session_id = f"{cls.id}_{subject.subject_id}_{group_idx}"
                    sessions.append(Session(
                        id=session_id,
                        class_id=cls.id,
                        subject_id=subject.subject_id,
                        teacher_ids=subject.teacher_ids,
                        allowed_room_types=group.allowed_room_types,
                        slot_duration=group.slot_duration,
                        class_size=cls.size,
                    ))
                    group_idx += 1
    return sessions
