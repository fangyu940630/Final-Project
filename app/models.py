from datetime import datetime

from sqlalchemy import (
    Column,
    Integer,
    String,
    ForeignKey,
    Text,
    DateTime,
)
from sqlalchemy.orm import relationship

from .database import Base


# -----------------------
# 使用者 User
# -----------------------
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    password = Column(String, nullable=False)
    role = Column(String, nullable=False)  # employer / freelancer

    # 評價（單向即可，避免 mapper 爆炸）
    ratings_given = relationship(
        "Rating",
        foreign_keys="[Rating.rater_id]",
        cascade="all, delete-orphan"
    )

    ratings_received = relationship(
        "Rating",
        foreign_keys="[Rating.target_id]",
        cascade="all, delete-orphan"
    )


# -----------------------
# 專案 Project
# -----------------------
class Project(Base):
    __tablename__ = "projects"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, index=True)
    description = Column(Text)

    status = Column(String, default="open")  # open / offered / done

    employer_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    freelancer_id = Column(Integer, ForeignKey("users.id"), nullable=True)

    quote = Column(Integer, nullable=True)

    employer = relationship("User", foreign_keys=[employer_id])
    freelancer = relationship("User", foreign_keys=[freelancer_id])

    # ⚠️ 不用 back_populates
    ratings = relationship("Rating", cascade="all, delete-orphan")


# -----------------------
# 評價 Rating（最終穩定版）
# -----------------------
class Rating(Base):
    __tablename__ = "ratings"

    id = Column(Integer, primary_key=True, index=True)

    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)

    rater_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    rater_role = Column(String(20), nullable=False)

    target_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    target_role = Column(String(20), nullable=False)

    score1 = Column(Integer, nullable=False)
    score2 = Column(Integer, nullable=False)
    score3 = Column(Integer, nullable=False)

    comment = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)

    # 單向即可，避免 mapper 互咬
    project = relationship(
    "Project",
    back_populates="ratings",
    overlaps="ratings"
    )





   
