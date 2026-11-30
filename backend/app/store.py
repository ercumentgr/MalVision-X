"""SQLite persistence for analysis summaries and separately loaded images."""
import os
from pathlib import Path

from sqlalchemy import JSON, String, Text, UniqueConstraint, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

ROOT = Path(os.environ.get("MALVISION_DATA", "storage")).resolve()
ROOT.mkdir(parents=True, exist_ok=True)
engine = create_engine(f"sqlite:///{ROOT / 'malvision.sqlite'}")
Session = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    """Declarative model registry."""


class Record(Base):
    """A static analysis with a content and settings identity."""
    __tablename__ = "analyses"
    __table_args__ = (UniqueConstraint("identity"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    identity: Mapped[str] = mapped_column(Text)
    result: Mapped[dict] = mapped_column(JSON)
    images: Mapped[dict] = mapped_column(JSON, deferred=True)


Base.metadata.create_all(engine)
