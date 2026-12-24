from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database import Base

if TYPE_CHECKING:
    from src.models.farm import Farm


class Farmer(Base):
    __tablename__ = "farmers"
    __table_args__ = (
        UniqueConstraint("treeo2_farmer_id", name="uq_farmers_treeo2_farmer_id"),
        CheckConstraint(
            "treeo2_farmer_id ~ '[^[:space:]]'",
            name="ck_farmers_treeo2_farmer_id_nonblank",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    treeo2_farmer_id: Mapped[str] = mapped_column(String(64))

    farms: Mapped[list["Farm"]] = relationship(back_populates="farmer", passive_deletes="all")
