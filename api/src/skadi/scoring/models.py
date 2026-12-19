"""Table of the settings of each team."""

from uuid import UUID

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from skadi.models import Base


class TeamScoring(Base):
    """How a team ranks races, as JSON. Without a row the first preset applies."""

    __tablename__ = "team_scorings"

    team_id: Mapped[UUID] = mapped_column(
        ForeignKey("teams.id", ondelete="CASCADE"), primary_key=True
    )
    document: Mapped[str]
