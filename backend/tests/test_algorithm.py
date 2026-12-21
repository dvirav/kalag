import random

import pytest

from app.algorithm import (
    Lock,
    Named,
    Person,
    PersonHistory,
    Sector,
    assign,
    violations,
)
from app.seed_data import GIRLS_ROOMS, ROOMS, SECTORS, TEAMS, fake_roster


# ------------------------------------------------------------------ fixtures


def world():
    teams = [Named(i, n) for i, n in enumerate(TEAMS)]
    rooms = [Named(i, n) for i, n in enumerate(ROOMS)]
    tid = {t.name: t.id for t in teams}
    rid = {r.name: r.id for r in rooms}
    people = [Person(i, tid[t], rid[r], r in GIRLS_ROOMS) for i, (_, t, r) in enumerate(fake_roster())]
    sectors = [
        Sector(i, name, scope, cleaners, units, gender=gender)
        for i, (name, scope, units, cleaners, _, _, gender) in enumerate(SECTORS)
    ]
    return people, sectors, teams, rooms


def check_hard(res, people, sectors, teams, rooms, absent=()):
    v = violations(res.assignments, people, sectors, teams, rooms, absent)
    assert v == [], v
    ids = [a.person_id for a in res.assignments]
    assert len(ids) == len(set(ids))
    assert not set(ids) & set(res.free)
    avail = {p.id for p in people} - set(absent)
    assert set(ids) | set(res.free) == avail
    # כל יחידה: מלאה או מדווחת כחוסר
    sec = {s.id: s for s in sectors}
    per_unit = {}
    for a in res.assignments:
        per_unit.setdefault((a.sector_id, a.unit_key), []).append(a)
    short = {(s.sector_id, s.unit_key): s.missing for s in res.shortages}
    for (sid, key), lst in per_unit.items():
        s = sec[sid]
        assert len(lst) + short.get((sid, key), 0) == s.cleaners


# ------------------------------------------------------------------ בסיס


def test_defaults_full_and_valid():
    people, sectors, teams, rooms = world()
    res = assign(people, sectors, teams, rooms, seed=1)
    check_hard(res, people, sectors, teams, rooms)
    assert res.shortages == []
    # 6 חדרים*2 + 4 כיתות*2 + 4 + 8 = 32
    assert len(res.assignments) == 32
    assert len(res.free) == 47 - 32


def test_every_room_gets_two_residents_and_class_two_from_team():
    people, sectors, teams, rooms = world()
    by = {p.id: p for p in people}
    res = assign(people, sectors, teams, rooms, seed=2)
    room_sec = next(s for s in sectors if s.scope == "room")
    class_sec = next(s for s in sectors if s.scope == "team")
    for r in rooms:
        mem = [a for a in res.assignments if a.sector_id == room_sec.id and a.unit_key == f"room:{r.id}"]
        assert len(mem) == 2
        assert all(by[a.person_id].room_id == r.id for a in mem)
    for t in teams:
        mem = [a for a in res.assignments if a.sector_id == class_sec.id and a.unit_key == f"team:{t.id}"]
        assert len(mem) == 2
        assert all(by[a.person_id].team_id == t.id for a in mem)


def test_seed_is_reproducible_and_random_without_seed():
    people, sectors, teams, rooms = world()
    a = assign(people, sectors, teams, rooms, seed=42)
    b = assign(people, sectors, teams, rooms, seed=42)
    assert a.assignments == b.assignments
    results = {tuple(sorted((x.person_id, x.sector_id) for x in assign(people, sectors, teams, rooms).assignments)) for _ in range(5)}
    assert len(results) > 1


@pytest.mark.parametrize("trial", range(500))
def test_500_random_draws_respect_constraints(trial):
    rng = random.Random(trial)
    people, sectors, teams, rooms = world()
    # מסדר אקראי: נעדרים אקראיים, מספרים אקראיים, היסטוריה אקראית
    absent = set(rng.sample([p.id for p in people], rng.randint(0, 20)))
    sectors = [
        Sector(s.id, s.name, s.scope, rng.randint(0, 9), rng.randint(1, 3) if s.scope == "all" else 1)
        for s in sectors
    ]
    history = {
        p.id: PersonHistory(att := rng.randint(0, 15), rng.randint(0, att), {})
        for p in people
    }
    res = assign(
        people, sectors, teams, rooms, absent, history,
        seed=trial, balance=rng.random() < 0.7, balance_rooms=rng.random() < 0.7,
    )
    check_hard(res, people, sectors, teams, rooms, absent)
    # אם יש חוסר, באמת אי אפשר היה למלא: אין אף צוער חוקי פנוי
    by = {p.id: p for p in people}
    for sh in res.shortages:
        s = next(x for x in sectors if x.id == sh.sector_id)
        if s.scope == "all":
            assert res.free == []
        elif s.scope == "room":
            rid = int(sh.unit_key.split(":")[1])
            assert not any(by[f].room_id == rid for f in res.free)
        else:
            tid = int(sh.unit_key.split(":")[1])
            assert not any(by[f].team_id == tid for f in res.free)


# ------------------------------------------------------------------ חוסרים


def test_shortage_when_room_has_one_resident():
    people, sectors, teams, rooms = world()
    room0 = [p.id for p in people if p.room_id == 0]
    absent = set(room0[1:])  # רק דייר אחד נשאר
    res = assign(people, sectors, teams, rooms, absent, seed=3)
    check_hard(res, people, sectors, teams, rooms, absent)
    sh = [s for s in res.shortages if s.unit_key == "room:0"]
    assert len(sh) == 1 and sh[0].missing == 1


def test_more_slots_than_people():
    people, sectors, teams, rooms = world()
    absent = {p.id for p in people[:30]}
    res = assign(people, sectors, teams, rooms, absent, seed=4)
    check_hard(res, people, sectors, teams, rooms, absent)
    assert res.shortages
    assert sum(s.missing for s in res.shortages) >= 32 - 17


# ------------------------------------------------------------------ נעילה


def test_locks_are_kept():
    people, sectors, teams, rooms = world()
    first = assign(people, sectors, teams, rooms, seed=5)
    kamanim = next(s for s in sectors if s.name == "מתחם קמ״נים")
    keep = [a for a in first.assignments if a.sector_id == kamanim.id][:3]
    locks = [Lock(a.person_id, a.sector_id, a.unit_key) for a in keep]
    for seed in range(20):
        res = assign(people, sectors, teams, rooms, seed=100 + seed, locks=locks)
        check_hard(res, people, sectors, teams, rooms)
        got = {(a.person_id, a.sector_id, a.unit_key) for a in res.assignments if a.locked}
        assert got == {(lk.person_id, lk.sector_id, lk.unit_key) for lk in locks}


def test_lock_of_absent_person_is_ignored():
    people, sectors, teams, rooms = world()
    lk = Lock(0, 3, "all:1")
    res = assign(people, sectors, teams, rooms, absent={0}, seed=6, locks=[lk])
    check_hard(res, people, sectors, teams, rooms, {0})


# ------------------------------------------------------------------ הוגנות


def simulate(n_draws, seed, absent_fn=lambda rng, people: set(), balance=True):
    """מריץ n מסדרים ברצף, ומעדכן היסטוריה כאילו כל מסדר סומן כ"בוצע"."""
    people, sectors, teams, rooms = world()
    rng = random.Random(seed)
    hist = {p.id: PersonHistory() for p in people}
    room_load = []
    for d in range(n_draws):
        absent = absent_fn(rng, people)
        res = assign(people, sectors, teams, rooms, absent, hist, seed=seed * 1000 + d, balance=balance)
        check_hard(res, people, sectors, teams, rooms, absent)
        load = {}
        for p in people:
            if p.id in absent:
                continue
            hist[p.id].attended += 1
        for a in res.assignments:
            h = hist[a.person_id]
            h.cleaned += 1
            h.by_sector[a.sector_id] = h.by_sector.get(a.sector_id, 0) + 1
            r = next(p.room_id for p in people if p.id == a.person_id)
            load[r] = load.get(r, 0) + 1
        room_load.append(load)
    return people, hist, room_load


@pytest.mark.parametrize("seed", range(10))
def test_fairness_after_10_draws_gap_at_most_2(seed):
    # בפועל (200 סימולציות) הפער הוא 1 כמעט תמיד; הבדיקה דורשת את הגדרת "גמור" מהמפרט.
    people, hist, _ = simulate(10, seed)
    cleaned = [h.cleaned for h in hist.values()]
    assert max(cleaned) - min(cleaned) <= 2, sorted(cleaned)


@pytest.mark.parametrize("seed", range(10))
def test_teams_balanced_each_draw(seed):
    """בכל מסדר, כמה נבחרו מכל צוות — לכל היותר 1 מהחלק היחסי (גם עם נעדרים)."""
    people, sectors, teams, rooms = world()
    by = {p.id: p for p in people}
    rng = random.Random(seed)
    hist = {p.id: PersonHistory() for p in people}
    for d in range(10):
        absent = set(rng.sample([p.id for p in people], rng.randint(0, 8)))
        res = assign(people, sectors, teams, rooms, absent, hist, seed=seed * 100 + d)
        check_hard(res, people, sectors, teams, rooms, absent)
        avail = [p for p in people if p.id not in absent]
        tot = len(res.assignments)
        for t in teams:
            share = tot * sum(p.team_id == t.id for p in avail) / len(avail)
            got = sum(by[a.person_id].team_id == t.id for a in res.assignments)
            assert abs(got - share) < 1, (t.name, got, share)
        for p in avail:
            hist[p.id].attended += 1
        for a in res.assignments:
            hist[a.person_id].cleaned += 1


@pytest.mark.parametrize("seed", range(5))
def test_rooms_balanced_each_draw(seed):
    """כל חדר נותן מספר מנקים יחסי לגודלו, בכל מסדר (סטייה של עד 1)."""
    people, _, room_load = simulate(10, seed)
    size = {}
    for p in people:
        size[p.room_id] = size.get(p.room_id, 0) + 1
    total = sum(size.values())
    for load in room_load:
        n = sum(load.values())
        for r, s in size.items():
            assert abs(load.get(r, 0) - s * n / total) <= 1.0, load


@pytest.mark.parametrize("seed", range(5))
def test_fairness_is_rate_based_with_absences(seed):
    """צוער שנעדר הרבה לא 'משלים חוב' — הקצב שלו דומה לשאר."""
    people, sectors, teams, rooms = world()
    rng = random.Random(seed)
    hist = {p.id: PersonHistory() for p in people}
    for d in range(20):
        absent = set(rng.sample([p.id for p in people if p.id > 2], 4))
        if d < 10:
            absent |= {0, 1, 2}
        res = assign(people, sectors, teams, rooms, absent, hist, seed=seed * 100 + d)
        for p in people:
            if p.id not in absent:
                hist[p.id].attended += 1
        for a in res.assignments:
            hist[a.person_id].cleaned += 1
    rates = {pid: h.cleaned / h.attended for pid, h in hist.items()}
    others = [r for pid, r in rates.items() if pid > 2]
    avg = sum(others) / len(others)
    for pid in (0, 1, 2):
        # לא יותר מ-2 ניקיונות מעל הקצב הממוצע ב-10 המסדרים שבהם היה
        assert hist[pid].cleaned <= avg * hist[pid].attended + 2, (rates[pid], avg)


def test_balance_off_is_pure_random():
    people, sectors, teams, rooms = world()
    hist = {p.id: PersonHistory(10, 10 if p.id < 20 else 0, {}) for p in people}
    res = assign(people, sectors, teams, rooms, history=hist, seed=9, balance=False)
    check_hard(res, people, sectors, teams, rooms)
    heavy = sum(1 for a in res.assignments if a.person_id < 20)
    assert heavy > 0  # בלי איזון גם מי שניקה הרבה יכול להיבחר

    res2 = assign(people, sectors, teams, rooms, history=hist, seed=9, balance=True)
    heavy2 = sum(1 for a in res2.assignments if a.person_id < 20)
    assert heavy2 < heavy


# ------------------------------------------------------------------ מגורי בנים / בנות


def test_gender_sectors_only_take_matching_people():
    people, sectors, teams, rooms = world()
    girls = {p.id for p in people if p.girl}
    assert 5 <= len(girls) <= 10
    by_name = {x.name: x for x in sectors}
    boys_s, girls_s = by_name["מגורי בנים"], by_name["מגורי בנות"]
    sectors = [
        Sector(x.id, x.name, x.scope, {boys_s.id: 4, girls_s.id: 3}.get(x.id, x.cleaners), x.units, gender=x.gender)
        for x in sectors
    ]
    for seed in range(40):
        res = assign(people, sectors, teams, rooms, seed=seed)
        check_hard(res, people, sectors, teams, rooms)
        in_girls = [a.person_id for a in res.assignments if a.sector_id == girls_s.id]
        in_boys = [a.person_id for a in res.assignments if a.sector_id == boys_s.id]
        assert len(in_girls) == 3 and set(in_girls) <= girls
        assert len(in_boys) == 4 and not set(in_boys) & girls
        assert not res.shortages


def test_gender_sector_shortage_when_not_enough_girls():
    people, sectors, teams, rooms = world()
    girls = [p.id for p in people if p.girl]
    girls_s = next(x for x in sectors if x.gender == "f")
    sectors = [
        Sector(x.id, x.name, x.scope, len(girls) + 2 if x.id == girls_s.id else 0, x.units, gender=x.gender)
        for x in sectors
    ]
    res = assign(people, sectors, teams, rooms, seed=1)
    check_hard(res, people, sectors, teams, rooms)
    assert {a.person_id for a in res.assignments} == set(girls)
    assert [(s.sector_id, s.missing) for s in res.shortages] == [(girls_s.id, 2)]


def test_violation_for_boy_in_girls_sector():
    people, sectors, teams, rooms = world()
    girls_s = next(x for x in sectors if x.gender == "f")
    boy = next(p for p in people if not p.girl)
    from app.algorithm import Assignment

    v = violations([Assignment(boy.id, girls_s.id, "all:1", None)], people, sectors, teams, rooms)
    assert "לא גר/ה בחדר בנות — לא למגורי בנות" in v[0]
