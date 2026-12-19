"""ברירות מחדל ונתוני פיתוח פיקטיביים. אין כאן שמות אמיתיים — ואסור שיהיו."""

TEAMS = ["שביט", "ברנגה", "ממן", "שמחוני"]
TEAM_SIZES = [12, 12, 12, 11]  # סה"כ 47

ROOMS = ["110", "111", "112", "201", "202", "203"]
ROOM_SIZES = [8, 8, 8, 8, 7, 8]  # סה"כ 47

# (שם, scope, units, cleaners, icon, color)
SECTORS = [
    ("חדר", "room", 1, 2, "bed", "#1d4ed8"),
    ("כיתה", "team", 1, 2, "school", "#7c3aed"),
    ("דק צוערים ורחבה", "all", 1, 4, "flag", "#0891b2"),
    ("מתחם קמ״נים", "all", 1, 8, "building", "#16a34a"),
    ("מתחם חוץ קמ״נים", "all", 1, 0, "trees", "#ca8a04"),
    ("מגורים", "all", 1, 0, "home", "#db2777"),
    ("הנפצות", "all", 1, 0, "wind", "#ea580c"),
]

# מתחמי הדגשים למסדר: (מפתח, שם, icon, color). הסדר כאן = הסדר במסך.
IMPORTANT_AREAS = [
    ("room", "חדר", "bed", "#1d4ed8"),
    ("living", "מגורים", "home", "#db2777"),
    ("kamanim", "מתחם קמ״נים", "building", "#16a34a"),
    ("kamanim_out", "מתחם חוץ קמ״נים", "trees", "#ca8a04"),
    ("deck", "דק צוערים", "flag", "#0891b2"),
    ("plaza", "רחבה", "sparkles", "#7c3aed"),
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
