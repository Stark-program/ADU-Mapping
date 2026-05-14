"""initial schema

Revision ID: 001
Revises:
Create Date: 2026-05-13
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSONB, ARRAY
import geoalchemy2

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")

    op.create_table(
        "parcels",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("regrid_id", sa.String, unique=True, index=True),
        sa.Column("address_full", sa.Text, nullable=False),
        sa.Column("address_street", sa.String),
        sa.Column("city", sa.String),
        sa.Column("state", sa.String, server_default="CA"),
        sa.Column("zip", sa.String, index=True),
        sa.Column("lat", sa.Float),
        sa.Column("lng", sa.Float),
        sa.Column("parcel_boundary", geoalchemy2.Geometry("POLYGON", srid=4326), nullable=False),
        sa.Column("lot_area_sqft", sa.Float),
        sa.Column("zoning_code", sa.String),
        sa.Column("zoning_desc", sa.String),
        sa.Column("land_use", sa.String),
        sa.Column("year_built", sa.Integer),
        sa.Column("living_area_sqft", sa.Float),
        sa.Column("assessed_value", sa.Float),
        sa.Column("estimated_value", sa.Float, index=True),
        sa.Column("owner_occupied", sa.Boolean),
        sa.Column("years_owned", sa.Integer),
        sa.Column("fetched_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index("idx_parcels_geom", "parcels", ["parcel_boundary"], postgresql_using="gist")

    op.create_table(
        "building_footprints",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("parcel_id", UUID(as_uuid=True), sa.ForeignKey("parcels.id", ondelete="CASCADE"), index=True),
        sa.Column("footprint", geoalchemy2.Geometry("POLYGON", srid=4326), nullable=False),
        sa.Column("area_sqft", sa.Float),
        sa.Column("source", sa.String, server_default="regrid"),
        sa.Column("label", sa.String),
    )

    op.create_table(
        "obstacles",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("parcel_id", UUID(as_uuid=True), sa.ForeignKey("parcels.id", ondelete="CASCADE"), index=True),
        sa.Column("geometry", geoalchemy2.Geometry("POLYGON", srid=4326), nullable=False),
        sa.Column("area_sqft", sa.Float),
        sa.Column("type", sa.String, nullable=False),
        sa.Column("source", sa.String, server_default="detected"),
        sa.Column("confidence", sa.Float, server_default="1.0"),
        sa.Column("notes", sa.Text),
    )

    op.create_table(
        "owners",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("parcel_id", UUID(as_uuid=True), sa.ForeignKey("parcels.id", ondelete="CASCADE"), unique=True, index=True),
        sa.Column("owner_name", sa.String),
        sa.Column("mailing_address", sa.Text),
        sa.Column("phone", sa.String),
        sa.Column("email", sa.String),
        sa.Column("source", sa.String),
        sa.Column("enriched_at", sa.DateTime(timezone=True)),
    )

    op.create_table(
        "eligibility_results",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("parcel_id", UUID(as_uuid=True), sa.ForeignKey("parcels.id", ondelete="CASCADE"), index=True),
        sa.Column("jurisdiction", sa.String, nullable=False, server_default="santa_barbara"),
        sa.Column("is_eligible", sa.Boolean, nullable=False),
        sa.Column("verdict_summary", sa.Text),
        sa.Column("rules_applied", JSONB),
        sa.Column("buildable_area", geoalchemy2.Geometry("POLYGON", srid=4326)),
        sa.Column("buildable_area_sqft", sa.Float),
        sa.Column("max_adu_sqft", sa.Float),
        sa.Column("setbacks_used", JSONB),
        sa.Column("obstacle_flags", JSONB),
        sa.Column("needs_manual_review", sa.Boolean, server_default="false"),
        sa.Column("analyzed_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.UniqueConstraint("parcel_id", "jurisdiction", name="uq_eligibility_parcel_jurisdiction"),
    )

    op.create_table(
        "adu_models",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String, nullable=False),
        sa.Column("sqft", sa.Float),
        sa.Column("width_ft", sa.Float),
        sa.Column("depth_ft", sa.Float),
        sa.Column("bedrooms", sa.Integer),
        sa.Column("bathrooms", sa.Integer),
        sa.Column("sprite_path", sa.String),
        sa.Column("model_path", sa.String),
        sa.Column("active", sa.Boolean, server_default="true"),
    )

    op.create_table(
        "render_jobs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("parcel_id", UUID(as_uuid=True), sa.ForeignKey("parcels.id")),
        sa.Column("adu_model_id", UUID(as_uuid=True), sa.ForeignKey("adu_models.id")),
        sa.Column("placement", geoalchemy2.Geometry("POINT", srid=4326)),
        sa.Column("rotation_deg", sa.Float, server_default="0"),
        sa.Column("status", sa.String, server_default="pending"),
        sa.Column("composite_path", sa.String),
        sa.Column("pdf_path", sa.String),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
    )

    op.create_table(
        "lead_scores",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("parcel_id", UUID(as_uuid=True), sa.ForeignKey("parcels.id", ondelete="CASCADE"), unique=True, index=True),
        sa.Column("total_score", sa.Float, nullable=False),
        sa.Column("score_breakdown", JSONB, nullable=False),
        sa.Column("value_score", sa.Float),
        sa.Column("equity_score", sa.Float),
        sa.Column("buildable_score", sa.Float),
        sa.Column("lot_score", sa.Float),
        sa.Column("obstacle_score", sa.Float),
        sa.Column("occupancy_score", sa.Float),
        sa.Column("scored_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index("idx_lead_scores_total", "lead_scores", [sa.text("total_score DESC")])

    op.create_table(
        "scan_jobs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.Text),
        sa.Column("scan_area", geoalchemy2.Geometry("POLYGON", srid=4326)),
        sa.Column("zip_codes", ARRAY(sa.String)),
        sa.Column("jurisdiction", sa.String, server_default="santa_barbara"),
        sa.Column("min_property_value", sa.Float, server_default="800000"),
        sa.Column("max_property_value", sa.Float, server_default="3000000"),
        sa.Column("status", sa.String, server_default="pending"),
        sa.Column("total_parcels", sa.Integer, server_default="0"),
        sa.Column("eligible_count", sa.Integer, server_default="0"),
        sa.Column("progress_pct", sa.Float, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
    )

    # Seed default ADU models
    op.execute("""
        INSERT INTO adu_models (id, name, sqft, width_ft, depth_ft, bedrooms, bathrooms)
        VALUES
            (gen_random_uuid(), '400 sqft Studio', 400, 20, 20, 0, 1),
            (gen_random_uuid(), '600 sqft 1BR', 600, 20, 30, 1, 1),
            (gen_random_uuid(), '800 sqft 2BR', 800, 20, 40, 2, 1)
    """)


def downgrade() -> None:
    op.drop_table("scan_jobs")
    op.drop_table("lead_scores")
    op.drop_table("render_jobs")
    op.drop_table("adu_models")
    op.drop_table("eligibility_results")
    op.drop_table("owners")
    op.drop_table("obstacles")
    op.drop_table("building_footprints")
    op.drop_table("parcels")
    op.execute("DROP EXTENSION IF EXISTS postgis")
