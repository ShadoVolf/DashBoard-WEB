"""Документация в приложении.

Сверено с DashBoard_New Documentation/db.py (полные DDL):
- `documentation`: Section, Title, Slug (UNIQUE), Content, SortOrder, CreatedAt/UpdatedAt/CreatedBy/UpdatedBy;
- `documentation_image`: DocID FK → documentation.ID ON DELETE CASCADE, Placeholder,
  MimeType, Data (LONGBLOB), Caption, UNIQUE(DocID, Placeholder).
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, LargeBinary, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from ..db import Base


class Documentation(Base):
    """Статья документации (`documentation`)."""

    __tablename__ = "documentation"

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True, autoincrement=True)
    section: Mapped[str] = mapped_column("Section", String(100), default="Общее")
    title: Mapped[str] = mapped_column("Title", String(255))
    slug: Mapped[str] = mapped_column("Slug", String(150), unique=True)
    content: Mapped[str] = mapped_column("Content", Text, default="")
    sort_order: Mapped[int] = mapped_column("SortOrder", Integer, default=0)
    created_at: Mapped[datetime] = mapped_column("CreatedAt", DateTime, server_default=func.current_timestamp())
    updated_at: Mapped[datetime] = mapped_column(
        "UpdatedAt", DateTime, server_default=func.current_timestamp(), onupdate=func.current_timestamp()
    )
    created_by: Mapped[str] = mapped_column("CreatedBy", String(255), default="")
    updated_by: Mapped[str] = mapped_column("UpdatedBy", String(255), default="")


class DocumentationImage(Base):
    """Картинка статьи (`documentation_image`)."""

    __tablename__ = "documentation_image"
    __table_args__ = (UniqueConstraint("DocID", "Placeholder", name="uq_doc_placeholder"),)

    id: Mapped[int] = mapped_column("ID", Integer, primary_key=True, autoincrement=True)
    doc_id: Mapped[int] = mapped_column(
        "DocID", Integer, ForeignKey("documentation.ID", ondelete="CASCADE"), index=True
    )
    placeholder: Mapped[str] = mapped_column("Placeholder", String(100))
    mime_type: Mapped[str] = mapped_column("MimeType", String(50), default="image/png")
    data: Mapped[bytes] = mapped_column("Data", LargeBinary)  # LONGBLOB в MySQL
    caption: Mapped[str] = mapped_column("Caption", String(255), default="")
