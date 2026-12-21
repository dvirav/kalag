"""merge plaza into deck — "דק צוערים" ו"רחבה" הם עכשיו מתחם אחד

Revision ID: e7a2b9c4d6f1
Revises: d5e8f3a1c2b4
Create Date: 2026-12-20 11:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e7a2b9c4d6f1'
down_revision: Union[str, Sequence[str], None] = 'd5e8f3a1c2b4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """אם כבר נכתבו דגשים ל"רחבה" — מצרפים אותם לסוף "דק צוערים ורחבה" ולא מאבדים אותם."""
    conn = op.get_bind()
    rows = dict(conn.execute(sa.text("SELECT area, text FROM important WHERE area IN ('deck', 'plaza')")).all())
    plaza = (rows.get('plaza') or '').strip()
    if plaza:
        deck = (rows.get('deck') or '').strip()
        merged = f"{deck}\n\nרחבה:\n{plaza}" if deck else f"רחבה:\n{plaza}"
        if 'deck' in rows:
            conn.execute(sa.text("UPDATE important SET text = :t WHERE area = 'deck'"), {"t": merged})
        else:
            conn.execute(sa.text("UPDATE important SET area = 'deck', text = :t WHERE area = 'plaza'"), {"t": merged})
    conn.execute(sa.text("DELETE FROM important WHERE area = 'plaza'"))


def downgrade() -> None:
    pass  # האיחוד לא מתבטל; "רחבה" פשוט תופיע ריקה אם תחזור לרשימה
