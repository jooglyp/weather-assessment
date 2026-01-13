"""initial schema

Revision ID: 20260112_0001
Revises: 
Create Date: 2026-01-12

"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "20260112_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "weather_observation",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("station_id", sa.String(), nullable=False),
        sa.Column("obs_date", sa.Date(), nullable=False),
        sa.Column("max_temp_c", sa.Float(), nullable=True),
        sa.Column("min_temp_c", sa.Float(), nullable=True),
        sa.Column("precip_mm", sa.Float(), nullable=True),
        sa.Column("source_file", sa.String(), nullable=True),
        sa.Column(
            "ingested_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.UniqueConstraint(
            "station_id", "obs_date", name="uq_weather_obs_station_date"
        ),
    )
    op.create_index(
        "ix_weather_obs_station_date",
        "weather_observation",
        ["station_id", "obs_date"],
        unique=False,
    )
    op.create_index(
        "ix_weather_obs_date",
        "weather_observation",
        ["obs_date"],
        unique=False,
    )

    op.create_table(
        "weather_yearly_stats",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("station_id", sa.String(), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("avg_max_temp_c", sa.Float(), nullable=True),
        sa.Column("avg_min_temp_c", sa.Float(), nullable=True),
        sa.Column("total_precip_cm", sa.Float(), nullable=True),
        sa.Column(
            "computed_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.UniqueConstraint("station_id", "year", name="uq_yearly_station_year"),
    )
    op.create_index(
        "ix_yearly_station_year",
        "weather_yearly_stats",
        ["station_id", "year"],
        unique=False,
    )
    op.create_index(
        "ix_yearly_year",
        "weather_yearly_stats",
        ["year"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_yearly_year", table_name="weather_yearly_stats")
    op.drop_index("ix_yearly_station_year", table_name="weather_yearly_stats")
    op.drop_table("weather_yearly_stats")

    op.drop_index("ix_weather_obs_date", table_name="weather_observation")
    op.drop_index("ix_weather_obs_station_date", table_name="weather_observation")
    op.drop_table("weather_observation")
