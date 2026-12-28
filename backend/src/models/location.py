from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database import Base

if TYPE_CHECKING:
    from src.models.farm import Farm


class Municipality(Base):
    __tablename__ = "municipalities"
    __table_args__ = (
        UniqueConstraint("name_key", name="uq_municipalities_name_key"),
        CheckConstraint(
            "name ~ '[^[:space:]]' AND name_key ~ '[^[:space:]]'",
            name="ck_municipalities_names_nonblank",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    name_key: Mapped[str] = mapped_column(String(160))

    administrative_posts: Mapped[list["AdministrativePost"]] = relationship(back_populates="municipality", passive_deletes="all")


class AdministrativePost(Base):
    __tablename__ = "administrative_posts"
    __table_args__ = (
        UniqueConstraint(
            "municipality_id",
            "name_key",
            name="uq_administrative_posts_municipality_name_key",
        ),
        CheckConstraint(
            "name ~ '[^[:space:]]' AND name_key ~ '[^[:space:]]'",
            name="ck_administrative_posts_names_nonblank",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    municipality_id: Mapped[int] = mapped_column(
        ForeignKey(
            "municipalities.id",
            name="fk_administrative_posts_municipality_id",
            ondelete="RESTRICT",
        )
    )
    name: Mapped[str] = mapped_column(String(160))
    name_key: Mapped[str] = mapped_column(String(160))

    municipality: Mapped[Municipality] = relationship(back_populates="administrative_posts")
    sucos: Mapped[list["Suco"]] = relationship(back_populates="administrative_post", passive_deletes="all")


class Suco(Base):
    __tablename__ = "sucos"
    __table_args__ = (
        UniqueConstraint(
            "administrative_post_id",
            "name_key",
            name="uq_sucos_administrative_post_name_key",
        ),
        CheckConstraint(
            "name ~ '[^[:space:]]' AND name_key ~ '[^[:space:]]'",
            name="ck_sucos_names_nonblank",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    administrative_post_id: Mapped[int] = mapped_column(
        ForeignKey(
            "administrative_posts.id",
            name="fk_sucos_administrative_post_id",
            ondelete="RESTRICT",
        )
    )
    name: Mapped[str] = mapped_column(String(160))
    name_key: Mapped[str] = mapped_column(String(160))

    administrative_post: Mapped[AdministrativePost] = relationship(back_populates="sucos")
    aldeias: Mapped[list["Aldeia"]] = relationship(back_populates="suco", passive_deletes="all")


class Aldeia(Base):
    __tablename__ = "aldeias"
    __table_args__ = (
        UniqueConstraint("suco_id", "name_key", name="uq_aldeias_suco_name_key"),
        CheckConstraint(
            "name ~ '[^[:space:]]' AND name_key ~ '[^[:space:]]'",
            name="ck_aldeias_names_nonblank",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    suco_id: Mapped[int] = mapped_column(ForeignKey("sucos.id", name="fk_aldeias_suco_id", ondelete="RESTRICT"))
    name: Mapped[str] = mapped_column(String(160))
    name_key: Mapped[str] = mapped_column(String(160))

    suco: Mapped[Suco] = relationship(back_populates="aldeias")
    farms: Mapped[list["Farm"]] = relationship(back_populates="aldeia", passive_deletes="all")
