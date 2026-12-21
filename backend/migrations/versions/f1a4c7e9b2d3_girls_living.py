"""girls rooms + sector gender; split "מגורים" into מגורי בנים / מגורי בנות

Revision ID: f1a4c7e9b2d3
Revises: e7a2b9c4d6f1
Create Date: 2026-12-21 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f1a4c7e9b2d3'
down_revision: Union[str, Sequence[str], None] = 'e7a2b9c4d6f1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('rooms') as b:
        b.add_column(sa.Column('girls', sa.Boolean(), nullable=False, server_default=sa.false()))
    with op.batch_alter_table('sectors') as b:
        b.add_column(sa.Column('gender', sa.String(length=1), nullable=True))

    conn = op.get_bind()

    # חדר הבנות: החדר של יעל (לבקשת הקל״פ). רק אם יש חדר אחד כזה — אחרת מסמנים ידנית ב"רשימה".
    rooms = {
        r for (r,) in conn.execute(sa.text(
            "SELECT DISTINCT room_id FROM people "
            "WHERE room_id IS NOT NULL AND (display_name = 'יעל' OR display_name LIKE 'יעל %')"
        ))
    }
    if len(rooms) == 1:
        conn.execute(sa.text("UPDATE rooms SET girls = :t WHERE id = :id"), {"t": True, "id": rooms.pop()})

    # "מגורים" → "מגורי בנים" (רק בנים) + "מגורי בנות" חדשה מיד אחריה (רק בנות).
    # DB ריק (התקנה חדשה) — לא נוגעים: bootstrap ממלא את הגזרות מ-seed_data.
    row = conn.execute(sa.text(
        "SELECT id, \"order\", enabled FROM sectors WHERE name = 'מגורים'"
    )).first()
    names = {n for (n,) in conn.execute(sa.text("SELECT name FROM sectors"))}
    if row is not None and 'מגורי בנים' not in names:
        sid, order, enabled = row
        conn.execute(sa.text("UPDATE sectors SET name = 'מגורי בנים', gender = 'm' WHERE id = :id"), {"id": sid})
        if 'מגורי בנות' not in names:
            conn.execute(sa.text("UPDATE sectors SET \"order\" = \"order\" + 1 WHERE \"order\" > :o"), {"o": order})
            sectors = sa.table(
                'sectors',
                sa.column('name', sa.String), sa.column('scope', sa.String), sa.column('units', sa.Integer),
                sa.column('cleaners', sa.Integer), sa.column('icon', sa.String), sa.column('color', sa.String),
                sa.column('order', sa.Integer), sa.column('enabled', sa.Boolean), sa.column('gender', sa.String),
            )
            op.bulk_insert(sectors, [dict(
                name='מגורי בנות', scope='all', units=1, cleaners=0, icon='home', color='#c026d3',
                order=order + 1, enabled=bool(enabled), gender='f',
            )])


def downgrade() -> None:
    with op.batch_alter_table('sectors') as b:
        b.drop_column('gender')
    with op.batch_alter_table('rooms') as b:
        b.drop_column('girls')
