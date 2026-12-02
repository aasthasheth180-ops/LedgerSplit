"""financial audit and reconciliation

Revision ID: 6c0af87de102
Revises: 6c0af87de101
Create Date: 2026-12-02 15:15:19.195862

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '6c0af87de102'
down_revision: Union[str, Sequence[str], None] = '6c0af87de101'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('financial_audit',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('group_id', sa.Integer(), nullable=False),
    sa.Column('sequence', sa.BigInteger(), nullable=False),
    sa.Column('entity_kind', sa.String(length=20), nullable=False),
    sa.Column('entity_id', sa.Integer(), nullable=False),
    sa.Column('operation', sa.String(length=40), nullable=False),
    sa.Column('provenance', sa.String(length=30), nullable=False),
    sa.Column('actor_id', sa.Integer(), nullable=True),
    sa.Column('correlation_id', sa.Uuid(), nullable=True),
    sa.Column('event_id', sa.Uuid(), nullable=True),
    sa.Column('occurred_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('before', postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True),
    sa.Column('after', postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('group_id', 'sequence', 'entity_kind', 'entity_id')
    )
    op.create_table('financial_finding_transitions',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('group_id', sa.Integer(), nullable=False),
    sa.Column('code', sa.String(length=40), nullable=False),
    sa.Column('entity_kind', sa.String(length=20), nullable=False),
    sa.Column('entity_id', sa.Integer(), nullable=False),
    sa.Column('checked_sequence', sa.BigInteger(), nullable=False),
    sa.Column('occurred_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('state', sa.String(length=12), nullable=False),
    sa.Column('evidence', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_financial_finding_transitions_group_id'), 'financial_finding_transitions', ['group_id'], unique=False)
    op.create_table('financial_payment_allocations',
    sa.Column('payment_id', sa.Integer(), autoincrement=False, nullable=False),
    sa.Column('group_id', sa.Integer(), nullable=False),
    sa.Column('request_id', sa.Integer(), nullable=False),
    sa.Column('amount', sa.Numeric(precision=12, scale=2), nullable=False),
    sa.CheckConstraint('amount > 0', name='ck_financial_allocation_positive'),
    sa.PrimaryKeyConstraint('payment_id')
    )
    op.create_index(op.f('ix_financial_payment_allocations_group_id'), 'financial_payment_allocations', ['group_id'], unique=False)
    op.create_table('financial_reconciliation_findings',
    sa.Column('group_id', sa.Integer(), autoincrement=False, nullable=False),
    sa.Column('code', sa.String(length=40), nullable=False),
    sa.Column('entity_kind', sa.String(length=20), nullable=False),
    sa.Column('entity_id', sa.Integer(), autoincrement=False, nullable=False),
    sa.Column('evidence', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('first_seen', sa.DateTime(timezone=True), nullable=False),
    sa.Column('last_seen', sa.DateTime(timezone=True), nullable=False),
    sa.Column('resolved_at', sa.DateTime(timezone=True), nullable=True),
    sa.PrimaryKeyConstraint('group_id', 'code', 'entity_kind', 'entity_id')
    )
    op.create_table('financial_reconciliation_runs',
    sa.Column('group_id', sa.Integer(), autoincrement=False, nullable=False),
    sa.Column('checked_sequence', sa.BigInteger(), nullable=False),
    sa.Column('checked_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('balances', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.PrimaryKeyConstraint('group_id')
    )


    # Freeze the cutover while reading the legacy snapshot. The locks conflict
    # with financial writes and are released when the migration commits.
    op.execute("""
        LOCK TABLE groups, group_members, expenses, expense_splits,
            payments, payment_requests IN SHARE MODE
    """)
    op.execute("""
        CREATE VIEW financial_ledger_snapshot AS
        SELECT g.id AS group_id, 'group'::text AS entity_kind, g.id AS entity_id,
            jsonb_build_object(
                'currency', g.currency, 'owner_id', g.created_by,
                'archived_at', g.archived_at AT TIME ZONE 'UTC',
                'deleted_at', g.deleted_at AT TIME ZONE 'UTC'
            ) AS state
        FROM groups g
        UNION ALL
        SELECT m.group_id, 'member', m.user_id, jsonb_build_object('role', m.role)
        FROM group_members m
        UNION ALL
        SELECT e.group_id, 'expense', e.id, jsonb_build_object(
            'amount', e.amount::text, 'payer_id', e.paid_by, 'description', e.description,
            'category', e.category, 'expense_date', e.expense_date, 'reference', e.reference,
            'split_method', e.split_method, 'voided_at', e.voided_at AT TIME ZONE 'UTC',
            'splits', COALESCE((
                SELECT jsonb_object_agg(s.user_id, s.amount_owed::text)
                FROM expense_splits s WHERE s.expense_id = e.id
            ), '{}'::jsonb)
        )
        FROM expenses e
        UNION ALL
        SELECT p.group_id, 'payment', p.id, jsonb_build_object(
            'amount', p.amount::text, 'sender_id', p.from_user_id,
            'recipient_id', p.to_user_id, 'status', p.status,
            'confirmed_at', p.confirmed_at AT TIME ZONE 'UTC'
        )
        FROM payments p
        UNION ALL
        SELECT r.group_id, 'request', r.id, jsonb_build_object(
            'amount', r.amount::text, 'debtor_id', r.debtor_id, 'requester_id', r.requester_id,
            'fulfilled_amount', r.fulfilled_amount::text, 'status', r.status,
            'description', r.description, 'due_date', r.due_date,
            'resolved_at', r.resolved_at AT TIME ZONE 'UTC'
        )
        FROM payment_requests r
    """)
    op.execute("""
        INSERT INTO financial_audit
            (group_id, sequence, entity_kind, entity_id, operation, provenance, occurred_at, after)
        SELECT group_id, 0, entity_kind, entity_id, 'opening_state', 'historical_cutover',
            statement_timestamp(), state
        FROM financial_ledger_snapshot
        ON CONFLICT (group_id, sequence, entity_kind, entity_id) DO NOTHING
    """)
    op.execute("""
        CREATE FUNCTION reject_financial_history_change()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Financial history is append-only';
        END
        $$
    """)
    for table in ("financial_audit", "financial_finding_transitions", "financial_payment_allocations"):
        op.execute(f"""
            CREATE TRIGGER protect_financial_history
            BEFORE UPDATE OR DELETE OR TRUNCATE ON {table}
            FOR EACH STATEMENT EXECUTE FUNCTION reject_financial_history_change()
        """)


def downgrade() -> None:
    op.execute("DROP VIEW financial_ledger_snapshot")
    op.execute("DROP FUNCTION reject_financial_history_change() CASCADE")
    """Downgrade schema."""
    op.drop_table('financial_reconciliation_runs')
    op.drop_table('financial_reconciliation_findings')
    op.drop_index(op.f('ix_financial_payment_allocations_group_id'), table_name='financial_payment_allocations')
    op.drop_table('financial_payment_allocations')
    op.drop_index(op.f('ix_financial_finding_transitions_group_id'), table_name='financial_finding_transitions')
    op.drop_table('financial_finding_transitions')
    op.drop_table('financial_audit')
