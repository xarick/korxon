"""So'rovnomalar va ovoz berish (anonim yoki ochiq).

Anonim so'rovnomada javob (`SurveyResponse`) kimnikiligi saqlanmaydi. Qayta ovoz bermaslik uchun
alohida `SurveyParticipant` jadvalida faqat «qatnashdi» belgisi turadi — vaqt va tartib raqamisiz,
shuning uchun javobni odamga bog'lab bo'lmaydi.
"""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import ARRAY, DateTime, ForeignKey, Integer, String, Text, false, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin, enum_column
from app.modules.access.audience import AudienceMixin


class SurveyStatus(StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    CLOSED = "closed"


class SurveyQuestionKind(StrEnum):
    SINGLE = "single"
    MULTIPLE = "multiple"
    TEXT = "text"
    RATING = "rating"  # 1–5 baho


class Survey(AudienceMixin, TimestampMixin, Base):
    __tablename__ = "surveys"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[SurveyStatus] = mapped_column(
        enum_column(SurveyStatus),
        default=SurveyStatus.DRAFT,
        server_default=SurveyStatus.DRAFT.value,
        index=True,
    )
    is_anonymous: Mapped[bool] = mapped_column(default=True, server_default=true())
    # Qatnashchilar ovoz bergach umumiy natijani ko'radimi
    results_visible: Mapped[bool] = mapped_column(default=False, server_default=false())
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    questions: Mapped[list["SurveyQuestion"]] = relationship(
        order_by="SurveyQuestion.position", cascade="all, delete-orphan", lazy="raise"
    )


class SurveyQuestion(Base):
    __tablename__ = "survey_questions"

    id: Mapped[int] = mapped_column(primary_key=True)
    survey_id: Mapped[int] = mapped_column(ForeignKey("surveys.id", ondelete="CASCADE"), index=True)
    kind: Mapped[SurveyQuestionKind] = mapped_column(enum_column(SurveyQuestionKind))
    text: Mapped[str] = mapped_column(Text)
    required: Mapped[bool] = mapped_column(default=True, server_default=true())
    position: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    options: Mapped[list["SurveyOption"]] = relationship(
        order_by="SurveyOption.position", cascade="all, delete-orphan", lazy="raise"
    )


class SurveyOption(Base):
    __tablename__ = "survey_options"

    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(
        ForeignKey("survey_questions.id", ondelete="CASCADE"), index=True
    )
    text: Mapped[str] = mapped_column(String(1000))
    position: Mapped[int] = mapped_column(Integer, default=0, server_default="0")


class SurveyParticipant(Base):
    """Kim qatnashgani (faqat qayta ovoz bermaslik uchun)."""

    __tablename__ = "survey_participants"

    survey_id: Mapped[int] = mapped_column(
        ForeignKey("surveys.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True
    )


class SurveyResponse(Base):
    """Bitta to'ldirilgan anketa. Anonim bo'lsa — `user_id` va vaqt saqlanmaydi."""

    __tablename__ = "survey_responses"

    id: Mapped[int] = mapped_column(primary_key=True)
    survey_id: Mapped[int] = mapped_column(ForeignKey("surveys.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    answers: Mapped[list["SurveyAnswer"]] = relationship(cascade="all, delete-orphan", lazy="raise")


class SurveyAnswer(Base):
    __tablename__ = "survey_answers"

    id: Mapped[int] = mapped_column(primary_key=True)
    response_id: Mapped[int] = mapped_column(
        ForeignKey("survey_responses.id", ondelete="CASCADE"), index=True
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("survey_questions.id", ondelete="CASCADE"), index=True
    )
    option_ids: Mapped[list[int]] = mapped_column(ARRAY(Integer), default=list, server_default="{}")
    text: Mapped[str | None] = mapped_column(Text)
    rating: Mapped[int | None] = mapped_column(Integer)
