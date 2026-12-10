"""unique dedup key; scrub rows withdrawn under the 0002 soft delete

Revision ID: 0003
Revises: 0002

dedup_key is UNIQUE and NULL for rejected or withdrawn reports. A plain UNIQUE on a nullable
column works the same on SQLite and PostgreSQL/YugabyteDB (NULLs do not collide), so no
partial index is needed. Existing duplicates (possible before this migration) keep the key
on the oldest report only; the others get NULL.

Withdrawn rows from 0002 kept their text. They are overwritten here, and their evidence
rows are deleted. The downgrade cannot restore that text. meko_memory_id is kept so a future
Meko sync can still delete the remote copy.

Online only (the data steps read rows; no `--sql` offline mode).
"""
import hashlib

from alembic import op
import sqlalchemy as sa

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None

WITHDRAWN = "[withdrawn]"


def dedup_key(fp, visibility, owner_id):
    """Frozen copy of app.services.dedup.dedup_key as of this migration (no app imports)."""
    if not fp:
        return None
    scope = "public" if visibility == "public" else f"private:{owner_id}"
    return hashlib.sha256(f"{scope}\x1f{fp}".encode("utf-8")).hexdigest()


def upgrade() -> None:
    with op.batch_alter_table('reports') as b:
        b.add_column(sa.Column('dedup_key', sa.String(length=64), nullable=True))

    t = sa.table('reports', *[sa.column(c, sa.String) for c in (
        'id', 'owner_id', 'visibility', 'moderation', 'fingerprint', 'dedup_key', 'claim', 'summary',
        'wrong_fact', 'correct_fact', 'library', 'language', 'library_version', 'tool_name',
        'model_name', 'payload_hash', 'meko_memory_id')],
        sa.column('withdrawn_at', sa.DateTime), sa.column('created_at', sa.DateTime))
    conn = op.get_bind()
    seen = set()
    rows = conn.execute(sa.select(t.c.id, t.c.owner_id, t.c.visibility, t.c.moderation, t.c.fingerprint,
                                  t.c.withdrawn_at).order_by(t.c.created_at, t.c.id)).all()
    for rid, owner, vis, mod, fp, withdrawn in rows:
        if withdrawn is not None:
            op.execute(sa.update(t).where(t.c.id == rid).values(
                claim=WITHDRAWN, summary=WITHDRAWN, wrong_fact=None, correct_fact=None, library=None,
                language=None, library_version=None, tool_name=None, model_name=None,
                payload_hash=None, fingerprint=None, dedup_key=None))  # meko_memory_id is kept on purpose
            continue
        key = None if mod == 'REJECTED' else dedup_key(fp, vis, owner)
        if key and key not in seen:
            seen.add(key)
            op.execute(sa.update(t).where(t.c.id == rid).values(dedup_key=key))
    wd = [r[0] for r in rows if r[5] is not None]
    if wd:
        ev = sa.table('report_evidence', sa.column('report_id', sa.String))
        op.execute(sa.delete(ev).where(ev.c.report_id.in_(wd)))
        tr = sa.table('report_transitions', sa.column('report_id', sa.String), sa.column('reason', sa.Text))
        op.execute(sa.update(tr).where(tr.c.report_id.in_(wd)).values(reason=None))

    with op.batch_alter_table('reports') as b:
        b.create_unique_constraint(op.f('uq_reports_dedup_key'), ['dedup_key'])


def downgrade() -> None:
    with op.batch_alter_table('reports') as b:
        b.drop_constraint(op.f('uq_reports_dedup_key'), type_='unique')
        b.drop_column('dedup_key')
