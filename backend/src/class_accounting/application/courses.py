from dataclasses import dataclass
from datetime import date
from uuid import UUID, uuid4

from class_accounting.application.ports import Courses
from class_accounting.domain.courses import Course
from class_accounting.domain.errors import DomainError, NotFound


@dataclass(frozen=True, slots=True, kw_only=True)
class CourseInput:
    name: str
    first_session_on: date
    first_session_number: int
    planned_sessions: int | None


def _require_unused_name(courses: Courses, course: Course) -> None:
    same_name = courses.by_name(course.name)
    if same_name is not None and same_name.id != course.id:
        raise DomainError("Another class already has this name.", "name")


def add_course(courses: Courses, data: CourseInput) -> Course:
    course = Course(
        id=uuid4(),
        name=data.name.strip(),
        first_session_on=data.first_session_on,
        first_session_number=data.first_session_number,
        planned_sessions=data.planned_sessions,
    )
    _require_unused_name(courses, course)
    courses.add(course)
    return course


def edit_course(courses: Courses, course_id: UUID, data: CourseInput) -> Course:
    current = courses.get(course_id)
    if current is None:
        raise NotFound("This class no longer exists.")
    edited = current.edited(
        name=data.name.strip(),
        first_session_on=data.first_session_on,
        first_session_number=data.first_session_number,
        planned_sessions=data.planned_sessions,
    )
    _require_unused_name(courses, edited)
    courses.save(edited)
    return edited
