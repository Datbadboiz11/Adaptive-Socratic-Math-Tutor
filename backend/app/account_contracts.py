"""Public contracts for accounts, login and the teacher dashboard."""
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, Field

from app.contracts import Contract, Identifier


class LoginRequest(Contract):
    username: str = Field(min_length=1, max_length=40)
    password: str = Field(min_length=1, max_length=128)


class AccountView(Contract):
    account_id: UUID
    username: str
    display_name: str
    role: Literal['student', 'teacher']
    student_id: Identifier | None = None
    must_change_password: bool


class LoginResult(Contract):
    access_token: str
    account: AccountView


class ChangePassword(Contract):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class NewStudent(Contract):
    display_name: str = Field(min_length=1, max_length=100)
    username: str | None = Field(default=None, max_length=40)


class CreateStudents(Contract):
    students: list[NewStudent] = Field(min_length=1, max_length=60)


class StudentCredentials(Contract):
    account_id: UUID
    display_name: str
    username: str
    temporary_password: str


class CreatedStudents(Contract):
    created: list[StudentCredentials]


class UsernameSuggestions(Contract):
    display_names: list[str] = Field(min_length=1, max_length=60)


class SuggestedUsernames(Contract):
    usernames: list[str]


class StudentStatus(Contract):
    disabled: bool


class TeacherStudent(Contract):
    account_id: UUID
    student_id: Identifier
    username: str
    display_name: str
    disabled: bool
    must_change_password: bool
    created_at: AwareDatetime
    session_count: int
    last_active_at: AwareDatetime | None = None
    estimated_skills: int
    weak_skills: int
    mean_mastery: float | None = None


class ClassSkill(Contract):
    skill_id: Identifier
    concept_id: str
    title: str
    students_estimated: int
    students_weak: int
    mean_mastery: float | None = None


class ClassMisconception(Contract):
    misconception_id: str
    skill_id: Identifier
    title: str
    students: int


class ClassOverview(Contract):
    student_count: int
    active_last_7_days: int
    weak_threshold: float
    skills: list[ClassSkill]
    misconceptions: list[ClassMisconception]


class StudentSession(Contract):
    session_id: UUID
    status: str
    topic_id: str
    created_at: AwareDatetime
    updated_at: AwareDatetime
