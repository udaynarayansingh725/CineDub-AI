"""Upgrade file size columns to BigInteger to support uploads over 2.14 GB.

Revision ID: 0002_bigint_file_sizes
Revises: 0001_initial_schema
Create Date: 2027-01-01
"""
from alembic import op
import sqlalchemy as sa


revision = "0002_bigint_file_sizes"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("video_files") as batch_op:
        batch_op.alter_column(
            "file_size_bytes",
            existing_type=sa.Integer(),
            type_=sa.BigInteger(),
            existing_nullable=False,
            existing_server_default="0",
        )
    with op.batch_alter_table("usage_records") as batch_op:
        batch_op.alter_column(
            "storage_bytes_used",
            existing_type=sa.Integer(),
            type_=sa.BigInteger(),
            existing_nullable=False,
            existing_server_default="0",
        )


def downgrade() -> None:
    with op.batch_alter_table("usage_records") as batch_op:
        batch_op.alter_column(
            "storage_bytes_used",
            existing_type=sa.BigInteger(),
            type_=sa.Integer(),
            existing_nullable=False,
            existing_server_default="0",
        )
    with op.batch_alter_table("video_files") as batch_op:
        batch_op.alter_column(
            "file_size_bytes",
            existing_type=sa.BigInteger(),
            type_=sa.Integer(),
            existing_nullable=False,
            existing_server_default="0",
        )
