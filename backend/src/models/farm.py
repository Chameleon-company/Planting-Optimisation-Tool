# Farm table model and reference tables
# For type hinting only, not runtime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, ForeignKey, Integer, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database import Base
from src.models.association import farm_agroforestry_association, farm_owners_association

if TYPE_CHECKING:
    from src.models.agroforestry_type import AgroforestryType
    from src.models.boundaries import FarmBoundary
    from src.models.farmer import Farmer
    from src.models.location import Aldeia
    from src.models.recommendations import Recommendation
    from src.models.soil_texture import SoilTexture
    from src.models.user import User
    from src.models.vpa import Vpa


class Farm(Base):
    __tablename__ = "farms"
    __table_args__ = (UniqueConstraint("programme_farm_code", name="uq_farms_programme_farm_code"),)
    # Column names
    id: Mapped[int] = mapped_column(primary_key=True)

    rainfall_mm: Mapped[int] = mapped_column()
    temperature_celsius: Mapped[int] = mapped_column()
    elevation_m: Mapped[int] = mapped_column()
    ph: Mapped[float] = mapped_column()  # 1 decimal point, enforced by Pydantic model
    soil_texture_id: Mapped[int] = mapped_column(ForeignKey("soil_textures.id", ondelete="CASCADE"))
    area_ha: Mapped[float] = mapped_column()  # 3 decimal points
    # None means "not recorded"; 0 means "recorded as no trees". Only Admins can set it,
    # through PUT /farms/{id}/baseline-tree-count.
    baseline_tree_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    # Trees the farmer plans to plant this season. None means not recorded. Set through
    # the general farm update (PUT /farms/{id}) by anyone who can edit the farm.
    planned_tree_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    latitude: Mapped[float] = mapped_column()  # 5 decimal points
    longitude: Mapped[float] = mapped_column()  # 5 decimal points
    coastal: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    riparian: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    nitrogen_fixing: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    shade_tolerant: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    bank_stabilising: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    slope: Mapped[float] = mapped_column()  # 2 decimal points
    name: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    external_id: Mapped[int | None] = mapped_column(Integer, unique=True, nullable=True, default=None)

    # Reports use RM-0000. The canonical stored format, source and farm mapping are unconfirmed.
    programme_farm_code: Mapped[str | None] = mapped_column(String(64))
    farmer_id: Mapped[int | None] = mapped_column(
        ForeignKey("farmers.id", name="fk_farms_farmer_id", ondelete="RESTRICT"),
        index=True,
    )
    aldeia_id: Mapped[int | None] = mapped_column(
        ForeignKey("aldeias.id", name="fk_farms_aldeia_id", ondelete="RESTRICT"),
        index=True,
    )
    vpa_id: Mapped[int | None] = mapped_column(ForeignKey("vpas.id", name="fk_farms_vpa_id", ondelete="RESTRICT"), index=True)

    # Imputation flags — True when the field was filled by the ML imputation service.

    elevation_m_imputed: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    slope_imputed: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    temperature_celsius_imputed: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    rainfall_mm_imputed: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    ph_imputed: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))

    # Relationships
    # -------------
    # Links a Farm object to its corresponding SoilTexture object (1:1)
    soil_texture: Mapped["SoilTexture"] = relationship(back_populates="farms")

    # Links a Farm object to a list of AgroforestryType objects (M:M)
    agroforestry_type: Mapped[list["AgroforestryType"]] = relationship(secondary=farm_agroforestry_association, back_populates="farms")
    # Links the farm to it's boundary Polygon entry in the boundary table
    boundary: Mapped["FarmBoundary"] = relationship(
        back_populates="farm",
        uselist=False,  # Apparently critical for 1:1
        cascade="all, delete-orphan",
    )

    recommendations: Mapped[list["Recommendation"]] = relationship(back_populates="farm", cascade="all, delete-orphan")

    # Links a Farm to the Users who own/supervise it (M:M)
    owners: Mapped[list["User"]] = relationship(secondary=farm_owners_association, back_populates="farms")

    farmer: Mapped["Farmer | None"] = relationship(back_populates="farms")
    aldeia: Mapped["Aldeia | None"] = relationship(back_populates="farms")
    vpa: Mapped["Vpa | None"] = relationship(back_populates="farms")

    def __repr__(self) -> str:
        """Returns the official string representation of the Farm object.
        Used primarily for debugging, logging, inspection.
        """
        return f"Farms(id={self.id!r}, rainfall_mm{self.rainfall_mm!r}, temp_c{self.temperature_celsius!r})"
