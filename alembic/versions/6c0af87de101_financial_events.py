"""Transactional financial event delivery."""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "6c0af87de101"
down_revision = "932cebfe4301"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "financial_event_sequences",
        sa.Column("group_id", sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column("sequence", sa.BigInteger(), nullable=False),
    )
    op.create_table(
        "financial_outbox",
        sa.Column("event_id", sa.Uuid(), primary_key=True),
        sa.Column("group_id", sa.Integer(), nullable=False),
        sa.Column("sequence", sa.BigInteger(), nullable=False),
        sa.Column("envelope", JSONB(), nullable=False),
        sa.Column("available_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.Column("claim_token", sa.Uuid()),
        sa.Column("lease_until", sa.DateTime(timezone=True)),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.UniqueConstraint("group_id", "sequence"),
    )
    op.create_index(
        "ix_financial_outbox_pending", "financial_outbox", ["available_at"],
        postgresql_where=sa.text("published_at IS NULL"),
    )
    op.create_table(
        "financial_inbox",
        sa.Column("consumer", sa.String(80), primary_key=True),
        sa.Column("event_id", sa.Uuid(), primary_key=True),
        sa.Column("group_id", sa.Integer(), nullable=False),
        sa.Column("sequence", sa.BigInteger(), nullable=False),
        sa.UniqueConstraint("consumer", "group_id", "sequence"),
    )
    op.create_table(
        "financial_reconciliation_triggers",
        sa.Column("group_id", sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column("sequence", sa.BigInteger(), nullable=False),
    )
    op.create_table(
        "financial_delivery_failures",
        sa.Column("consumer", sa.String(80), primary_key=True),
        sa.Column("topic", sa.String(249), primary_key=True),
        sa.Column("partition", sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column("offset", sa.BigInteger(), primary_key=True, autoincrement=False),
        sa.Column("reason", sa.String(40), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("dead_lettered_at", sa.DateTime(timezone=True)),
    )


def downgrade():
    op.drop_table("financial_delivery_failures")
    op.drop_table("financial_reconciliation_triggers")
    op.drop_table("financial_inbox")
    op.drop_table("financial_outbox")
    op.drop_table("financial_event_sequences")
