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
from app.modules.auth.models import PasswordReset, RefreshToken
from app.modules.bookings.models import Booking, BookingResource
from app.modules.candidates.models import Candidate, Interview, Vacancy
from app.modules.courses.models import Course, CourseEnrollment, CourseLesson, LessonProgress
from app.modules.documents.models import Document, DocumentRecipient, DocumentTemplate
from app.modules.employees.models import Employee
from app.modules.helpdesk.models import HelpdeskCategory, HelpdeskEvent, HelpdeskTicket
from app.modules.knowledge.models import KnowledgeArticle, KnowledgeCategory, KnowledgeVersion
from app.modules.notifications.models import Notification
from app.modules.onboarding.models import (
    OnboardingProcess,
    OnboardingStep,
    OnboardingTemplate,
    OnboardingTemplateStep,
)
from app.modules.organization.models import Branch, Department, Organization, Position
from app.modules.reminders.models import ReminderLog
from app.modules.requests.models import (
    ApprovalDelegation,
    EmployeeRequest,
    RequestApproval,
    VacationAdjustment,
)
from app.modules.surveys.models import (
    Survey,
    SurveyAnswer,
    SurveyOption,
    SurveyParticipant,
    SurveyQuestion,
    SurveyResponse,
)
from app.modules.tasks.models import ChecklistItem, Project, Task, TaskComment
from app.modules.users.models import User
from app.modules.warehouse.models import StockBalance, StockMovement, Warehouse, WarehouseProduct

__all__ = [
    "AccessRole",
    "Announcement",
    "AnnouncementRead",
    "Answer",
    "ApprovalDelegation",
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
    "ChecklistItem",
    "Course",
    "CourseEnrollment",
    "CourseLesson",
    "Department",
    "Document",
    "DocumentRecipient",
    "DocumentTemplate",
    "Employee",
    "EmployeeRequest",
    "HelpdeskCategory",
    "HelpdeskEvent",
    "HelpdeskTicket",
    "Interview",
    "KnowledgeArticle",
    "KnowledgeCategory",
    "KnowledgeVersion",
    "LessonProgress",
    "Notification",
    "OnboardingProcess",
    "OnboardingStep",
    "OnboardingTemplate",
    "OnboardingTemplateStep",
    "Organization",
    "PasswordReset",
    "Position",
    "Project",
    "Question",
    "QuestionOption",
    "RefreshToken",
    "ReminderLog",
    "RequestApproval",
    "StockBalance",
    "StockMovement",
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
    "Vacancy",
    "VacationAdjustment",
    "Warehouse",
    "WarehouseProduct",
]
