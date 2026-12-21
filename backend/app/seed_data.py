"""ברירות מחדל ונתוני פיתוח פיקטיביים. אין כאן שמות אמיתיים — ואסור שיהיו."""

TEAMS = ["שביט", "ברנגה", "ממן", "שמחוני"]
TEAM_SIZES = [12, 12, 12, 11]  # סה"כ 47

ROOMS = ["110", "111", "112", "201", "202", "203"]
ROOM_SIZES = [8, 8, 8, 8, 7, 8]  # סה"כ 47
GIRLS_ROOMS = {"203"}  # חדר הבנות

# gender: None = כולם, "m" = רק בנים, "f" = רק בנות (רק לגזרה כללית)

# (שם, scope, units, cleaners, icon, color, gender)
SECTORS = [
    ("חדר", "room", 1, 2, "bed", "#1d4ed8", None),
    ("כיתה", "team", 1, 2, "school", "#7c3aed", None),
    ("דק צוערים ורחבה", "all", 1, 4, "flag", "#0891b2", None),
    ("מתחם קמ״נים", "all", 1, 8, "building", "#16a34a", None),
    ("מתחם חוץ קמ״נים", "all", 1, 0, "trees", "#ca8a04", None),
    ("מגורי בנים", "all", 1, 0, "home", "#db2777", "m"),
    ("מגורי בנות", "all", 1, 0, "home", "#c026d3", "f"),
    ("הנפצות", "all", 1, 0, "wind", "#ea580c", None),
]

# מתחמי הדגשים למסדר: (מפתח, שם, icon, color). הסדר כאן = הסדר במסך.
IMPORTANT_AREAS = [
    ("room", "חדר", "bed", "#1d4ed8"),
    ("living", "מגורים", "home", "#db2777"),
    ("kamanim", "מתחם קמ״נים", "building", "#16a34a"),
    ("kamanim_out", "מתחם חוץ קמ״נים", "trees", "#ca8a04"),
    ("deck", "דק צוערים ורחבה", "flag", "#0891b2"),
    ("classes", "כיתות", "school", "#7c3aed"),
    ("tuesday", "גזרות שלישי", "calendar", "#ea580c"),
]

ABSENCE_REASONS = ["רוחב", "גימלים", "לא בבסיס", "אחר"]

# שמות פיקטיביים לפיתוח בלבד
FAKE_NAMES = [
    "אלון", "בני", "גיל", "דור", "הדר", "ורד", "זיו", "חן", "טל", "יובל",
    "כרמל", "ליאור", "מעיין", "נועם", "סהר", "עדי", "פז", "צור", "קשת", "רון",
    "שחר", "תום", "אביב", "ברק", "גלעד", "דניאל", "הראל", "זוהר", "חיים", "יונתן",
    "כפיר", "לביא", "מתן", "ניר", "עומר", "פלג", "רועי", "שגב", "תמיר", "אורי",
    "בר", "גפן", "דביר", "איתי", "נדב", "עידו", "שי",
]


def fake_roster(seed: int = 7):
    """47 צוערים פיקטיביים: (שם, צוות, חדר). חדר 203 (בנות) מקבל את השמות האחרונים."""
    import random

    rng = random.Random(seed)
    team_slots = [t for t, n in zip(TEAMS, TEAM_SIZES) for _ in range(n)]
    room_slots = [r for r, n in zip(ROOMS, ROOM_SIZES) for _ in range(n)]
    rng.shuffle(team_slots)
    return [(name, t, r) for name, t, r in zip(FAKE_NAMES, team_slots, room_slots)]
