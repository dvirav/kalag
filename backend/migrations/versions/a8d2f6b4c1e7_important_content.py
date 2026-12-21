"""דגשים למסדר — התוכן שהקל״פ מסר (21.12), לכל המתחמים + "גזרות שלישי"

Revision ID: a8d2f6b4c1e7
Revises: f1a4c7e9b2d3
Create Date: 2026-12-21 10:30:00.000000

פורמט: שורה = נקודה; שורה שנגמרת ב-":" = כותרת; שורה שמתחילה ב-"!" = הערה מודגשת;
"תווית: טקסט" בתוך נקודה — התווית מודגשת.
טקסט שכבר היה במתחם לא הולך לאיבוד: נשמר ב-settings תחת important_backup_2026_12_21.
"""
from datetime import datetime, timezone
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a8d2f6b4c1e7'
down_revision: Union[str, Sequence[str], None] = 'f1a4c7e9b2d3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

BACKUP_KEY = 'important_backup_2026_12_21'

_TOILETS_COMMON = """\
3 גלילי נייר בכל תא
אסלות נקיות, והתאים מנוקים ביסודיות עם החומר הירוק נגד אבנית
בחמישי: החומר הירוק נגד פטרת"""

_TOILETS_END = """\
כיורים ומראות: בלי שערות בכיור ובלי אבק
תעלת הניקוז מצוחצחת"""

_FAULT = "תקלה או סתימה: לעדכן את הרס״ר במסדר ולרשום בטבלת הבינוי"

TEXTS = {
    'room': """\
! רק כשהפלוגה שלנו מעמידה את המסדר
ניקיון:
לטאטא, לסדר את הארוניות ולשטוף
אבק: מיטות, מדפים, תריסים וחלונות
להחליף את הפח
לנקות את הפילטרים במזגן
מצעים:
המצעים בתוך הארונות
אין מקום בארון: לגלגל את המצעים ולהשאיר על המיטה (לפי עילי, 18.12)""",

    'living': f"""\
כניסות:
מגורי בנים ומגורי בנות: עלים, פחים וזבל בסביבת הכניסה
מאחורי מגורי הבנים: לנקות גם שם (ביקשו ב־15.12)
מסדרונות ומדרגות (קומות 1–2, בנים ובנות):
נציג עומד במסדרון
לפנות ציוד שלא צריך
לנקות היטב, בלי עקבות במסדרונות ובמדרגות
לנקות גם בצדי המדרגות
שירותים ומקלחות (בנים: קומה 2 · בנות: קומות 1–2):
{_TOILETS_COMMON}
לצחצח עובש ואבנית בתאי המקלחת
לשטוף את כל השירותים והמקלחות
{_TOILETS_END}
להחליף פחים
שירותי הבנות בקומה 1: לפנות גם את ארון האשפה
לסדר את ארון הניקיון
{_FAULT}""",

    'kamanim': f"""\
כניסה:
עלים וזבל, כולל השבילים בכניסה (הערה מ־15.12)
פנים המתחם:
ספסלים, זבל, ספרייה וריהוט שבור
פינת פריסה:
! כבר היו על זה הערות מהמ״פים
למלא את המיחם במים עד הסוף
לנקות כל 4 שעות
לשמור על העמדה נקייה
שירותי בנים ושירותי בנות:
{_TOILETS_COMMON}
לשטוף את כל השירותים
{_TOILETS_END}
להחליף פחים
לסדר את ארון הניקיון
{_FAULT}""",

    'kamanim_out': """\
אל״ח קק״ס: פחים וזבל
שביל החורשה: בלי עלים על השביל, ולהרים זבל מסביב
פינת עישון קק״ס: עלים ובדלים
פינת עישון קמ״נים (מאחורי הכיתות, על הכביש): בדלים, זבל וענפים""",

    'deck': """\
! הרס״ר ביקש במיוחד לנקות את הדק ואת הרחבה
לנקות עלים
להחליף פחים
להרים זבל""",

    'classes': """\
! רק כשהפלוגה שלנו מעמידה את המסדר
סידור וניקיון:
לסדר עמדות וכיסאות ולנקות שולחנות
לוודא שהמחשבים והציוד עובדים
לרוקן פחים ולנקות את הלוח
רצפה:
סמרטוט רטוב בלבד, לא לשטוף: הרצפה מפרקט
תקלות:
תקלת בינוי: לרשום בטבלה ולעדכן את המפקדים ואת עילי""",

    'tuesday': """\
! רק בימי שלישי, ורק צילום
בניין 28 · הבשור: שלישי ב־08:00
בניין לבן · פארן: שלישי ב־20:00 (הגזרה שלנו)""",
}


def upgrade() -> None:
    conn = op.get_bind()
    old = {a: t for a, t in conn.execute(sa.text("SELECT area, text FROM important")) if (t or '').strip()}
    settings = sa.table('settings', sa.column('key', sa.String), sa.column('value', sa.JSON))
    if old and conn.execute(sa.text("SELECT 1 FROM settings WHERE key = :k"), {"k": BACKUP_KEY}).first() is None:
        op.bulk_insert(settings, [{"key": BACKUP_KEY, "value": old}])
    now = datetime.now(timezone.utc)
    important = sa.table(
        'important', sa.column('area', sa.String), sa.column('text', sa.Text),
        sa.column('updated_at', sa.DateTime(timezone=True)),
    )
    existing = {a for (a,) in conn.execute(sa.text("SELECT area FROM important"))}
    for area, text in TEXTS.items():
        if area in existing:
            conn.execute(
                important.update().where(important.c.area == area).values(text=text, updated_at=now)
            )
        else:
            op.bulk_insert(important, [{"area": area, "text": text, "updated_at": now}])


def downgrade() -> None:
    pass  # תוכן בלבד; הגיבוי נשאר ב-settings
