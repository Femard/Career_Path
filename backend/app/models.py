from sqlalchemy import Column, String, Integer, Boolean, Text, Date, DateTime, JSON
from sqlalchemy.sql import func
from app.database import Base
import uuid


def _uuid() -> str:
    return str(uuid.uuid4())


class CareerEventModel(Base):
    __tablename__ = "career_events"

    id = Column(String, primary_key=True, default=_uuid)
    type = Column(String, nullable=False)  # study, work, training, other
    title = Column(String, nullable=False)
    institution = Column(String, nullable=True)
    start_year = Column(Integer, nullable=False)
    end_year = Column(Integer, nullable=True)
    is_current = Column(Boolean, default=False)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class ObjectiveModel(Base):
    __tablename__ = "objectives"

    id = Column(String, primary_key=True, default=_uuid)
    title = Column(String, nullable=False)
    location = Column(String, nullable=False)
    color = Column(String, nullable=False)
    is_visible = Column(Boolean, default=True)
    path_data = Column(JSON, nullable=True)  # Serialized CareerPath
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class SavedResourceModel(Base):
    __tablename__ = "saved_resources"

    id = Column(String, primary_key=True, default=_uuid)
    source = Column(String, nullable=False)  # youtube, arxiv, adzuna, llm
    resource_type = Column(String, nullable=False)  # video, paper, course, article, job
    title = Column(String, nullable=False)
    url = Column(String, nullable=False, unique=True)
    author = Column(String, nullable=True)
    description = Column(Text, nullable=True)
    thumbnail_url = Column(String, nullable=True)
    extra = Column(JSON, default=dict)
    objective_id = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class ScenarioModel(Base):
    __tablename__ = "scenarios"

    id = Column(String, primary_key=True, default=_uuid)
    name = Column(String, nullable=False)
    target_role = Column(String, nullable=False)
    target_field = Column(String, nullable=True)
    country = Column(String, nullable=False)
    city = Column(String, nullable=False)
    params = Column(JSON, default=dict)  # seniority, remote, notes...
    status = Column(String, default="draft")  # draft, ready, error
    result = Column(JSON, nullable=True)  # Serialized SimulationResult
    error = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class SkillModel(Base):
    __tablename__ = "skills"

    id = Column(String, primary_key=True, default=_uuid)
    name = Column(String, nullable=False, unique=True)
    category = Column(String, default="technical")  # technical, tool, language, soft
    level = Column(Integer, default=1)  # 1-5
    target_level = Column(Integer, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class CertificationProgressModel(Base):
    __tablename__ = "certification_progress"

    id = Column(String, primary_key=True, default=_uuid)
    certification_id = Column(String, nullable=False, unique=True)
    status = Column(String, default="todo")  # todo, in_progress, obtained
    started_at = Column(Date, nullable=True)
    obtained_at = Column(Date, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
