"""moderation states PENDING/POTENTIAL/VERIFIED/REJECTED, ai_verdict + ai_confidence,
dedup fingerprint, consent token hash

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-09

Portable: batch mode for SQLite (it recreates tables there, as SQLite needs), plain ALTER on
PostgreSQL/YugabyteDB (batch 'auto' never rebuilds a table on those). Data is mapped:
submitted->PENDING, under_review->POTENTIAL, confirmed->VERIFIED, rejected->REJECTED.
Consent tokens are short-lived (10 min), so existing rows are deleted (they have no
token hash and could never be redeemed).

Online only: the data steps read rows, so `alembic upgrade --sql` (offline) is not supported.
Downgrade drops ai_confidence, duplicate_count, fingerprint and consent_tokens.token_hash;
that data is lost.
"""
import hashlib
import re
import unicodedata

from alembic import op
import sqlalchemy as sa

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None

# Frozen copy of app.services.dedup.fingerprint as of this migration. Do not pull in application modules
# here: a later change to the rule must not change what this migration writes.
_PUNCT = re.compile(r"[^\w\s]", re.UNICODE)
_SPACE = re.compile(r"\s+")


def fingerprint(library, library_version, claim):
    t = _SPACE.sub(" ", _PUNCT.sub(" ", unicodedata.normalize("NFKC", claim or "").casefold())).strip()
    parts = ((library or "").strip().lower(), (library_version or "").strip().lower(), t)
    return hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()

OLD = ('submitted', 'under_review', 'confirmed', 'rejected')
NEW = ('PENDING', 'POTENTIAL', 'VERIFIED', 'REJECTED')
VERDICTS = ('CONFIRMED_HALLUCINATION', 'POTENTIAL_HALLUCINATION', 'VERIFIED_INFORMATION', 'INSUFFICIENT_EVIDENCE')


def _in(col, values):
    return f"{col} IN ({', '.join(repr(v) for v in values)})"


def _map_states(table, columns, mapping):
    t = sa.table(table, *[sa.column(c, sa.String) for c in columns])
    for col in columns:
        c = t.c[col]
        for old, new in mapping.items():
            op.execute(sa.update(t).where(c == old).values({col: new}))


def upgrade() -> None:
    # 1. drop the old CHECKs, rename verdict, add the new columns
    with op.batch_alter_table('reports') as b:
        b.drop_constraint(op.f('ck_reports_moderation'), type_='check')
        b.drop_constraint(op.f('ck_reports_verdict'), type_='check')
        b.drop_constraint(op.f('ck_reports_confirmed_needs_moderation'), type_='check')
        b.alter_column('verdict', new_column_name='ai_verdict', existing_type=sa.String(length=32),
                       existing_nullable=False)
        b.add_column(sa.Column('ai_confidence', sa.Float(), nullable=True))
        b.add_column(sa.Column('fingerprint', sa.String(length=64), nullable=True))
        b.add_column(sa.Column('duplicate_count', sa.Integer(), server_default='0', nullable=False))
    with op.batch_alter_table('report_transitions') as b:
        b.drop_constraint(op.f('ck_report_transitions_from_state'), type_='check')
        b.drop_constraint(op.f('ck_report_transitions_to_state'), type_='check')

    # 2. data
    mapping = dict(zip(OLD, NEW))
    _map_states('reports', ['moderation'], mapping)
    _map_states('report_transitions', ['from_state', 'to_state'], mapping)
    op.execute(sa.delete(sa.table('consent_tokens')))
    _backfill_fingerprints()

    # 3. new CHECKs, index, consent token hash
    with op.batch_alter_table('reports') as b:
        b.create_check_constraint(op.f('ck_reports_moderation'), _in('moderation', NEW))
        b.create_check_constraint(op.f('ck_reports_verdict'), _in('ai_verdict', VERDICTS))
        b.create_check_constraint(
            op.f('ck_reports_confirmed_needs_moderation'),
            "ai_verdict <> 'CONFIRMED_HALLUCINATION' OR moderation = 'VERIFIED'")
        b.create_check_constraint(
            op.f('ck_reports_ai_confidence_range'),
            'ai_confidence IS NULL OR (ai_confidence >= 0 AND ai_confidence <= 1)')
        b.create_index('ix_reports_fingerprint', ['fingerprint'], unique=False)
    with op.batch_alter_table('report_transitions') as b:
        b.create_check_constraint(op.f('ck_report_transitions_from_state'), _in('from_state', NEW))
        b.create_check_constraint(op.f('ck_report_transitions_to_state'), _in('to_state', NEW))
    with op.batch_alter_table('consent_tokens') as b:
        b.add_column(sa.Column('token_hash', sa.String(length=64), nullable=False))
        b.create_unique_constraint(op.f('uq_consent_tokens_token_hash'), ['token_hash'])


def _backfill_fingerprints() -> None:
    t = sa.table('reports', sa.column('id', sa.String), sa.column('library', sa.String),
                 sa.column('library_version', sa.String), sa.column('claim', sa.Text),
                 sa.column('fingerprint', sa.String))
    conn = op.get_bind()
    for rid, lib, ver, claim in conn.execute(sa.select(t.c.id, t.c.library, t.c.library_version, t.c.claim)).all():
        op.execute(sa.update(t).where(t.c.id == rid).values(fingerprint=fingerprint(lib, ver, claim)))


def downgrade() -> None:
    with op.batch_alter_table('consent_tokens') as b:
        b.drop_constraint(op.f('uq_consent_tokens_token_hash'), type_='unique')
        b.drop_column('token_hash')
    with op.batch_alter_table('reports') as b:
        b.drop_constraint(op.f('ck_reports_moderation'), type_='check')
        b.drop_constraint(op.f('ck_reports_verdict'), type_='check')
        b.drop_constraint(op.f('ck_reports_confirmed_needs_moderation'), type_='check')
        b.drop_constraint(op.f('ck_reports_ai_confidence_range'), type_='check')
        b.drop_index('ix_reports_fingerprint')
    with op.batch_alter_table('report_transitions') as b:
        b.drop_constraint(op.f('ck_report_transitions_from_state'), type_='check')
        b.drop_constraint(op.f('ck_report_transitions_to_state'), type_='check')

    mapping = dict(zip(NEW, OLD))
    _map_states('reports', ['moderation'], mapping)
    _map_states('report_transitions', ['from_state', 'to_state'], mapping)

    with op.batch_alter_table('reports') as b:
        b.drop_column('duplicate_count')
        b.drop_column('fingerprint')
        b.drop_column('ai_confidence')
        b.alter_column('ai_verdict', new_column_name='verdict', existing_type=sa.String(length=32),
                       existing_nullable=False)
        b.create_check_constraint(op.f('ck_reports_moderation'), _in('moderation', OLD))
        b.create_check_constraint(op.f('ck_reports_verdict'), _in('verdict', VERDICTS))
        b.create_check_constraint(
            op.f('ck_reports_confirmed_needs_moderation'),
            "verdict <> 'CONFIRMED_HALLUCINATION' OR moderation = 'confirmed'")
    with op.batch_alter_table('report_transitions') as b:
        b.create_check_constraint(op.f('ck_report_transitions_from_state'), _in('from_state', OLD))
        b.create_check_constraint(op.f('ck_report_transitions_to_state'), _in('to_state', OLD))
