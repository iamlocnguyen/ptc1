"""Registry of all five PTC1 teacher-style code walkthrough lessons."""

from __future__ import annotations

from scripts.media.walkthrough_lessons.hoang_thanh import LESSON_HOANG_THANH
from scripts.media.walkthrough_lessons.lan import LESSON_LAN
from scripts.media.walkthrough_lessons.loc import LESSON_LOC
from scripts.media.walkthrough_lessons.manh import LESSON_MANH
from scripts.media.walkthrough_lessons.tran_thanh import LESSON_TRAN_THANH

ALL_LESSONS = (
    LESSON_LOC,
    LESSON_MANH,
    LESSON_TRAN_THANH,
    LESSON_LAN,
    LESSON_HOANG_THANH,
)

LESSONS_BY_KEY = {lesson.key: lesson for lesson in ALL_LESSONS}

__all__ = ["ALL_LESSONS", "LESSONS_BY_KEY"]
