"""Barcha modellarni bitta joyda import qiladi (Alembic va mapper sozlanishi uchun)."""

from app.modules.access.models import AccessRole, UserGroup, UserPermission
from app.modules.announcements.models import Announcement, AnnouncementRead
from app.modules.assessments.models import (
    Answer,
    Assessment,
    Assignment,
    Attempt,
    Question,
    QuestionOption,
)
from app.modules.assets.models import Asset, AssetEvent
from app.modules.attachments.models import Attachment
from app.modules.attendance.models import Attendance, CalendarDay
from app.modules.audit.models import AuditLog
from app.modules.auth.models import RefreshToken
from app.modules.bookings.models import Booking, BookingResource
from app.modules.candidates.models import Candidate
from app.modules.employees.models import Employee
from app.modules.notifications.models import Notification
from app.modules.organization.models import Branch, Department, Organization, Position
from app.modules.requests.models import EmployeeRequest, RequestApproval
from app.modules.surveys.models import (
    Survey,
    SurveyAnswer,
    SurveyOption,
    SurveyParticipant,
    SurveyQuestion,
    SurveyResponse,
)
from app.modules.tasks.models import Task, TaskComment
from app.modules.users.models import User

__all__ = [
    "AccessRole",
    "Announcement",
    "AnnouncementRead",
    "Answer",
    "Assessment",
    "Asset",
    "AssetEvent",
    "Assignment",
    "Attachment",
    "Attempt",
    "Attendance",
    "AuditLog",
    "Booking",
    "BookingResource",
    "Branch",
    "CalendarDay",
    "Candidate",
    "Department",
    "Employee",
    "EmployeeRequest",
    "Notification",
    "Organization",
    "Position",
    "Question",
    "QuestionOption",
    "RefreshToken",
    "RequestApproval",
    "Survey",
    "SurveyAnswer",
    "SurveyOption",
    "SurveyParticipant",
    "SurveyQuestion",
    "SurveyResponse",
    "Task",
    "TaskComment",
    "User",
    "UserGroup",
    "UserPermission",
]
