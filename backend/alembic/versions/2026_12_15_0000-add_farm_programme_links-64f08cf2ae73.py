"""Add farmer, location and VPA reference data and optional farm links.

Revision ID: 64f08cf2ae73
Revises: b1c2d3e4f5g6
Create Date: 2026-12-15

"""

import sqlalchemy as sa

from alembic import op

revision = "64f08cf2ae73"
down_revision = "b1c2d3e4f5g6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "farmers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("treeo2_farmer_id", sa.String(64), nullable=False),
        sa.UniqueConstraint("treeo2_farmer_id", name="uq_farmers_treeo2_farmer_id"),
        sa.CheckConstraint("treeo2_farmer_id ~ '[^[:space:]]'", name="ck_farmers_treeo2_farmer_id_nonblank"),
    )
    op.create_table(
        "municipalities",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("name_key", sa.String(160), nullable=False),
        sa.UniqueConstraint("name_key", name="uq_municipalities_name_key"),
        sa.CheckConstraint("name ~ '[^[:space:]]' AND name_key ~ '[^[:space:]]'", name="ck_municipalities_names_nonblank"),
    )
    op.create_table(
        "administrative_posts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("municipality_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("name_key", sa.String(160), nullable=False),
        sa.ForeignKeyConstraint(["municipality_id"], ["municipalities.id"], name="fk_administrative_posts_municipality_id", ondelete="RESTRICT"),
        sa.UniqueConstraint("municipality_id", "name_key", name="uq_administrative_posts_municipality_name_key"),
        sa.CheckConstraint("name ~ '[^[:space:]]' AND name_key ~ '[^[:space:]]'", name="ck_administrative_posts_names_nonblank"),
    )
    op.create_table(
        "sucos",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("administrative_post_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("name_key", sa.String(160), nullable=False),
        sa.ForeignKeyConstraint(["administrative_post_id"], ["administrative_posts.id"], name="fk_sucos_administrative_post_id", ondelete="RESTRICT"),
        sa.UniqueConstraint("administrative_post_id", "name_key", name="uq_sucos_administrative_post_name_key"),
        sa.CheckConstraint("name ~ '[^[:space:]]' AND name_key ~ '[^[:space:]]'", name="ck_sucos_names_nonblank"),
    )
    op.create_table(
        "aldeias",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("suco_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("name_key", sa.String(160), nullable=False),
        sa.ForeignKeyConstraint(["suco_id"], ["sucos.id"], name="fk_aldeias_suco_id", ondelete="RESTRICT"),
        sa.UniqueConstraint("suco_id", "name_key", name="uq_aldeias_suco_name_key"),
        sa.CheckConstraint("name ~ '[^[:space:]]' AND name_key ~ '[^[:space:]]'", name="ck_aldeias_names_nonblank"),
    )
    op.create_table(
        "vpa_implementers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("name_key", sa.String(160), nullable=False),
        sa.UniqueConstraint("name_key", name="uq_vpa_implementers_name_key"),
        sa.CheckConstraint("name ~ '[^[:space:]]' AND name_key ~ '[^[:space:]]'", name="ck_vpa_implementers_names_nonblank"),
    )
    op.create_table(
        "vpas",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("gs_id", sa.String(64), nullable=False),
        sa.Column("implementer_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["implementer_id"], ["vpa_implementers.id"], name="fk_vpas_implementer_id", ondelete="RESTRICT"),
        sa.UniqueConstraint("gs_id", name="uq_vpas_gs_id"),
        sa.CheckConstraint("name ~ '[^[:space:]]' AND gs_id ~ '[^[:space:]]'", name="ck_vpas_name_and_gs_id_nonblank"),
    )
    op.create_index("ix_vpas_implementer_id", "vpas", ["implementer_id"])

    op.add_column("farms", sa.Column("programme_farm_code", sa.String(64), nullable=True))
    op.create_unique_constraint("uq_farms_programme_farm_code", "farms", ["programme_farm_code"])

    for column, target in (("farmer_id", "farmers"), ("aldeia_id", "aldeias"), ("vpa_id", "vpas")):
        op.add_column("farms", sa.Column(column, sa.Integer(), nullable=True))
        op.create_foreign_key(f"fk_farms_{column}", "farms", target, [column], ["id"], ondelete="RESTRICT")
        op.create_index(f"ix_farms_{column}", "farms", [column])


def downgrade() -> None:
    for column in ("vpa_id", "aldeia_id", "farmer_id"):
        op.drop_index(f"ix_farms_{column}", table_name="farms")
        op.drop_constraint(f"fk_farms_{column}", "farms", type_="foreignkey")
        op.drop_column("farms", column)

    op.drop_constraint("uq_farms_programme_farm_code", "farms", type_="unique")
    op.drop_column("farms", "programme_farm_code")

    op.drop_index("ix_vpas_implementer_id", table_name="vpas")
    op.drop_table("vpas")
    op.drop_table("vpa_implementers")
    op.drop_table("aldeias")
    op.drop_table("sucos")
    op.drop_table("administrative_posts")
    op.drop_table("municipalities")
    op.drop_table("farmers")
