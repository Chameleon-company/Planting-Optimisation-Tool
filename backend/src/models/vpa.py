from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database import Base

if TYPE_CHECKING:
    from src.models.farm import Farm


class VpaImplementer(Base):
    __tablename__ = "vpa_implementers"
    __table_args__ = (
        UniqueConstraint("name_key", name="uq_vpa_implementers_name_key"),
        CheckConstraint(
            "name ~ '[^[:space:]]' AND name_key ~ '[^[:space:]]'",
            name="ck_vpa_implementers_names_nonblank",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    name_key: Mapped[str] = mapped_column(String(160))

    vpas: Mapped[list["Vpa"]] = relationship(back_populates="implementer", passive_deletes="all")


class Vpa(Base):
    __tablename__ = "vpas"
    __table_args__ = (
        UniqueConstraint("gs_id", name="uq_vpas_gs_id"),
        CheckConstraint(
            "name ~ '[^[:space:]]' AND gs_id ~ '[^[:space:]]'",
            name="ck_vpas_name_and_gs_id_nonblank",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    gs_id: Mapped[str] = mapped_column(String(64))
    implementer_id: Mapped[int] = mapped_column(
        ForeignKey("vpa_implementers.id", name="fk_vpas_implementer_id", ondelete="RESTRICT"),
        index=True,
    )

    implementer: Mapped[VpaImplementer] = relationship(back_populates="vpas")
    farms: Mapped[list["Farm"]] = relationship(back_populates="vpa", passive_deletes="all")
