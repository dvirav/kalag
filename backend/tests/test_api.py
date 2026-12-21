import datetime as dt


def today():
    return dt.date(2026, 12, 20).isoformat()


# ------------------------------------------------------------------ הרשאות


def test_no_names_without_code(client):
    for path in ["/api/roster", "/api/draws", "/api/stats"]:
        r = client.get(path)
        assert r.status_code == 401, path
        assert "אלון" not in r.text
    assert client.get("/api/me").json() == {"editor": False}


def test_wrong_code_and_rate_limit(client):
    for _ in range(5):
        assert client.post("/api/auth", json={"code": "0000"}).status_code == 401
    r = client.post("/api/auth", json={"code": "4321"})
    assert r.status_code == 429  # גם הקוד הנכון נחסם אחרי 5 כישלונות


def test_rate_limit_not_bypassed_by_spoofed_forwarded_for(client):
    """מזייף X-Forwarded-For שונה בכל ניסיון — עדיין נחסם (לפי הערך שהפרוקסי מוסיף, ובמגבלה הכוללת)."""
    for i in range(5):
        h = {"X-Forwarded-For": f"10.0.0.{i}, 203.0.113.7"}
        assert client.post("/api/auth", json={"code": "0000"}, headers=h).status_code == 401
    h = {"X-Forwarded-For": "10.9.9.9, 203.0.113.7"}
    assert client.post("/api/auth", json={"code": "4321"}, headers=h).status_code == 429
    # גם אם כל ניסיון נראה כמו IP אחר לגמרי — אחרי 20 כישלונות הכול נחסם
    for i in range(15):
        h = {"X-Forwarded-For": f"198.51.100.{i}"}
        assert client.post("/api/auth", json={"code": "0000"}, headers=h).status_code == 401
    h = {"X-Forwarded-For": "192.0.2.1"}
    assert client.post("/api/auth", json={"code": "4321"}, headers=h).status_code == 429


def test_login_sets_cookie(editor):
    assert editor.get("/api/me").json() == {"editor": True}
    r = editor.get("/api/roster")
    assert r.status_code == 200
    data = r.json()
    assert len(data["people"]) == 47
    assert len(data["teams"]) == 4 and len(data["rooms"]) == 6
    assert [x["name"] for x in data["sectors"]][:2] == ["חדר", "כיתה"]
    assert "dusty" not in data["sectors"][0]
    assert data["settings"]["absence_reasons"] == ["רוחב", "גימלים", "לא בבסיס", "אחר"]


def test_forged_cookie_rejected(client):
    client.cookies.set("misdar_edit", "eyJlZGl0Ijp0cnVlfQ.fake.sig")
    assert client.get("/api/roster").status_code == 401


# ------------------------------------------------------------------ ייבוא


def test_import_dry_run_then_apply(editor):
    text = "שם\tצוות\tחדר\nאלון\tממן\t110\nחדש אחד\tצוות שביט\tחדר 203\nשבור\tממן\n\nחדש אחד, ברנגה, 111\nזר, צוות חדש, 999\n"
    r = editor.put("/api/roster/import?dry_run=1", json={"text": text})
    assert r.status_code == 200
    out = r.json()
    st = [row["status"] for row in out["rows"]]
    assert st[0] == "skip"
    assert "error" in st  # "שבור" — חסר חדר; כפילות "חדש אחד"
    assert out["new_teams"] == ["חדש"]  # הקידומת "צוות" מוסרת
    assert out["new_rooms"] == ["999"]
    assert out["applied"] is False
    # עדיין 47
    assert len(editor.get("/api/roster").json()["people"]) == 47

    r = editor.put("/api/roster/import", json={"text": text})
    assert r.json()["applied"] is True
    roster = editor.get("/api/roster").json()
    names = {p["display_name"]: p for p in roster["people"]}
    assert "חדש אחד" in names and "זר" in names
    room = {x["id"]: x["name"] for x in roster["rooms"]}
    assert room[names["חדש אחד"]["room_id"]] == "203"


def test_import_deactivate_missing(editor):
    r = editor.put("/api/roster/import", json={"text": "אלון,שביט,110", "deactivate_missing": True})
    assert len(r.json()["deactivated"]) == 46
    active = [p for p in editor.get("/api/roster").json()["people"] if p["active"]]
    assert [p["display_name"] for p in active] == ["אלון"]


# ------------------------------------------------------------------ הגרלה מקצה לקצה


def _create(editor, **kw):
    body = {"target_date": today(), **kw}
    r = editor.post("/api/draws", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def test_draw_defaults(editor):
    d = _create(editor, seed=1)
    assert d["status"] == "draft"
    assert len(d["assignments"]) == 32
    assert len(d["free"]) == 15
    assert d["shortages"] == [] and d["violations"] == []
    assert d["share_token"] and len(d["share_token"]) >= 16
    # רק גזרות פעילות עם מנקים מקבלות שיבוץ
    used = {a["sector_id"] for a in d["assignments"]}
    names = {x["id"]: x["name"] for x in d["sectors"]}
    assert {names[i] for i in used} == {"חדר", "כיתה", "דק צוערים ורחבה", "מתחם קמ״נים"}


def test_draw_with_absences_and_overrides(editor):
    roster = editor.get("/api/roster").json()
    pids = [p["id"] for p in roster["people"]]
    sec = {x["name"]: x["id"] for x in roster["sectors"]}
    absences = [{"person_id": pids[0], "reason": "רוחב"}, {"person_id": pids[1], "reason": "סיבה חופשית"}]
    sectors = [{"sector_id": sec["מגורי בנים"], "cleaners": 3}]
    d = _create(editor, absences=absences, sectors=sectors, seed=3)
    assigned = {a["person_id"] for a in d["assignments"]}
    assert not assigned & {pids[0], pids[1]}
    assert sum(1 for a in d["assignments"] if a["sector_id"] == sec["מגורי בנים"]) == 3
    assert len(d["absences"]) == 2
    assert len(assigned) + len(d["free"]) == 45


def test_negative_cleaners_rejected(editor):
    roster = editor.get("/api/roster").json()
    sid = roster["sectors"][0]["id"]
    r = editor.post("/api/draws", json={"target_date": today(), "sectors": [{"sector_id": sid, "cleaners": -1}]})
    assert r.status_code == 422


def test_no_standers_anywhere(editor):
    """המסדר מורכב רק ממנקים — אין עומדים ב-API."""
    d = _create(editor, seed=4)
    assert all("is_stander" not in a for a in d["assignments"])
    assert all("standers" not in x for x in d["sectors"])
    assert all("standers" not in x for x in editor.get("/api/roster").json()["sectors"])
    assert all("stood" not in p for p in editor.get("/api/stats").json()["people"])


def test_swap_with_violation_warns_then_undo(editor):
    d = _create(editor, seed=5)
    room_asg = [a for a in d["assignments"] if a["unit_key"].startswith("room:")]
    a, b = room_asg[0], next(x for x in room_asg if x["unit_key"] != room_asg[0]["unit_key"])
    before = d["assignments"]
    swapped = []
    for x in before:
        y = dict(x)
        if x["person_id"] == a["person_id"]:
            y["person_id"], y["manual"] = b["person_id"], True
        elif x["person_id"] == b["person_id"]:
            y["person_id"], y["manual"] = a["person_id"], True
        swapped.append(y)
    r = editor.put(f"/api/draws/{d['id']}/state", json={"assignments": swapped})
    assert r.status_code == 200
    v = r.json()["violations"]
    assert len(v) == 2 and all("לא גר" in x for x in v)
    # undo = שליחת המצב הקודם
    r = editor.put(f"/api/draws/{d['id']}/state", json={"assignments": before})
    assert r.json()["violations"] == []


def test_duplicate_in_state_rejected(editor):
    d = _create(editor, seed=6)
    asg = d["assignments"]
    asg[1] = {**asg[1], "person_id": asg[0]["person_id"]}
    assert editor.put(f"/api/draws/{d['id']}/state", json={"assignments": asg}).status_code == 422


def test_lock_then_redraw_keeps_locked(editor):
    d = _create(editor, seed=7)
    asg = d["assignments"]
    for x in asg[:4]:
        x["locked"] = True
    editor.put(f"/api/draws/{d['id']}/state", json={"assignments": asg})
    for seed in (11, 12, 13):
        r = editor.post(f"/api/draws/{d['id']}/redraw", json={"seed": seed}).json()
        locked = {(x["person_id"], x["unit_key"]) for x in r["assignments"] if x["locked"]}
        assert locked == {(x["person_id"], x["unit_key"]) for x in asg[:4]}
        assert len(r["assignments"]) == 32


def test_finalize_counts_in_stats_and_history(editor):
    stats0 = editor.get("/api/stats").json()
    assert stats0["draws"] == 0
    d1 = _create(editor, seed=8)
    _create(editor, seed=9)  # טיוטה — לא נספרת
    editor.patch(f"/api/draws/{d1['id']}", json={"status": "final", "note": "בוצע"})
    st = editor.get("/api/stats").json()
    assert st["draws"] == 1
    by = {p["person_id"]: p for p in st["people"]}
    assert sum(p["cleaned"] for p in st["people"]) == 32
    assert all(p["attended"] == 1 for p in by.values())
    lst = editor.get("/api/draws").json()
    assert len(lst) == 2
    assert {x["status"] for x in lst} == {"draft", "final"}


def test_history_balances_next_draw(editor):
    # 5 מסדרים סופיים ברצף — פער הניקיון לא עולה על 1–2
    for i in range(5):
        d = _create(editor, seed=100 + i)
        editor.patch(f"/api/draws/{d['id']}", json={"status": "final"})
    st = editor.get("/api/stats").json()
    c = [p["cleaned"] for p in st["people"]]
    assert max(c) - min(c) <= 2


def test_delete_draw(editor):
    d = _create(editor, seed=10)
    assert editor.delete(f"/api/draws/{d['id']}").json() == {"deleted": True}
    assert editor.get(f"/api/draws/{d['id']}").status_code == 404


# ------------------------------------------------------------------ שיתוף


def test_share_link_read_only(editor):
    d = _create(editor, seed=12)
    token = d["share_token"]
    editor.post("/api/logout")
    editor.cookies.clear()
    r = editor.get(f"/api/share/{token}")
    assert r.status_code == 200
    data = r.json()
    assert data["share_token"] is None and data["seed"] is None
    assert len(data["people"]) == len(data["assignments"]) == 32  # רק המשובצים
    assert data["free"] == [] and data["absences"] == []
    assert data["violations"] == []
    assert editor.get("/api/share/not-a-real-token-xxxxx").status_code == 404
    # עדיין אי אפשר לערוך
    assert editor.patch(f"/api/draws/{d['id']}", json={"status": "final"}).status_code == 401


def test_rotate_token(editor):
    d = _create(editor, seed=13)
    new = editor.post(f"/api/draws/{d['id']}/rotate-token").json()["share_token"]
    assert new != d["share_token"]
    assert editor.get(f"/api/share/{d['share_token']}").status_code == 404


# ------------------------------------------------------------------ CRUD


def test_crud_people_teams_sectors(editor):
    roster = editor.get("/api/roster").json()
    t = editor.post("/api/teams", json={"name": "צוות בדיקה"}).json()
    assert editor.post("/api/teams", json={"name": "צוות בדיקה"}).status_code == 409
    p = editor.post("/api/people", json={"display_name": "  בודק  ", "team_id": t["id"], "room_id": roster["rooms"][0]["id"]}).json()
    assert p["display_name"] == "בודק"
    assert editor.delete(f"/api/teams/{t['id']}").status_code == 409  # יש בו צוער
    editor.patch(f"/api/people/{p['id']}", json={"active": False})
    assert editor.delete(f"/api/people/{p['id']}").json() == {"deleted": True}
    assert editor.delete(f"/api/teams/{t['id']}").json() == {"deleted": True}

    s = editor.post("/api/sectors", json={"name": "מטבח", "scope": "all", "cleaners": 3, "icon": "utensils", "color": "#ff0000"}).json()
    assert s["order"] > 0
    assert editor.patch(f"/api/sectors/{s['id']}", json={"cleaners": 99}).status_code == 422
    editor.put("/api/sectors/defaults", json=[{"sector_id": s["id"], "cleaners": 4}])
    got = next(x for x in editor.get("/api/roster").json()["sectors"] if x["id"] == s["id"])
    assert got["cleaners"] == 4


def test_person_with_history_is_deactivated_not_deleted(editor):
    d = _create(editor, seed=14)
    pid = d["assignments"][0]["person_id"]
    assert editor.delete(f"/api/people/{pid}").json() == {"deleted": False, "deactivated": True}


def test_settings_reasons(editor):
    r = editor.put("/api/settings", json={"absence_reasons": ["רוחב", "  ", "תורנות", "רוחב"]})
    assert r.json()["absence_reasons"] == ["רוחב", "תורנות"]
    assert editor.put("/api/settings", json={"absence_reasons": []}).status_code == 422


def test_spa_fallback_and_api_404(client):
    assert client.get("/api/nope").status_code == 404
    assert client.get("/api/health").json() == {"ok": True}


# ------------------------------------------------------------------ "רק אני מגריל"


def test_every_write_route_requires_code(client):
    """כל נתיב שמשנה משהו (או מחזיר שמות) חסום בלי קוד — כולל נתיבים עתידיים."""
    from app.main import app

    open_routes = {("POST", "/api/auth"), ("POST", "/api/logout"), ("GET", "/api/me"),
                   ("GET", "/api/health"), ("GET", "/api/share/{token}"), ("GET", "/api/public/latest"),
                   ("GET", "/api/public/important"),
                   # נקודות בדגשים: לבקשת הקל״פ כל אחד מוסיף ומוריד (בלי שמות, עם מגבלת קצב)
                   ("POST", "/api/public/important/{key}/points"),
                   ("POST", "/api/public/important/{key}/points/remove")}
    checked = 0
    for path, ops in app.openapi()["paths"].items():
        for method in ops:
            method = method.upper()
            if (method, path) in open_routes:
                continue
            url = path.replace("{id_}", "1").replace("{token}", "x").replace("{key}", "room")
            resp = client.request(method, url, json={})
            assert resp.status_code == 401, (method, path, resp.status_code)
            checked += 1
    assert checked >= 25


def test_revoke_other_devices(client):
    from fastapi.testclient import TestClient

    from app.main import app

    other = TestClient(app)
    assert other.post("/api/auth", json={"code": "4321"}).status_code == 200
    assert client.post("/api/auth", json={"code": "4321"}).status_code == 200
    assert other.get("/api/roster").status_code == 200
    assert client.post("/api/auth/revoke-others").status_code == 200
    assert client.get("/api/roster").status_code == 200  # המכשיר שלי נשאר
    assert other.get("/api/roster").status_code == 401  # האחר נותק


# ------------------------------------------------------------------ צופים בלי קוד


def test_public_latest_shows_only_published(editor):
    assert editor.get("/api/public/latest").status_code == 404
    pids = [p["id"] for p in editor.get("/api/roster").json()["people"]]
    d1 = _create(editor, seed=21, absences=[{"person_id": pids[0], "reason": "גימלים"}])
    d2 = _create(editor, seed=22)
    anon = editor.__class__(editor.app)
    assert anon.get("/api/public/latest").status_code == 404  # טיוטות לא נראות
    r = editor.patch(f"/api/draws/{d1['id']}", json={"published": True}).json()
    assert r["published"] is True
    pub = anon.get("/api/public/latest").json()
    assert pub["id"] == d1["id"] and pub["share_token"] is None and pub["seed"] is None
    # רק המשובצים: בלי "לא משתתפים" (וסיבות) ובלי "פנויים"
    assert pub["absences"] == [] and pub["free"] == []
    assert len(pub["people"]) == len(pub["assignments"]) == 32
    assert pids[0] not in {p["id"] for p in pub["people"]}
    assert "גימלים" not in anon.get("/api/public/latest").text
    # הגרלה מחדש מבטלת פרסום
    editor.post(f"/api/draws/{d1['id']}/redraw", json={"seed": 5})
    assert anon.get("/api/public/latest").status_code == 404
    editor.patch(f"/api/draws/{d2['id']}", json={"published": True})
    assert anon.get("/api/public/latest").json()["id"] == d2["id"]
    # פרסום דורס את הקודם — גם אם הקודם לתאריך מאוחר יותר
    editor.patch(f"/api/draws/{d1['id']}", json={"published": True})
    later = editor.post("/api/draws", json={"target_date": "2030-01-01", "seed": 7}).json()
    editor.patch(f"/api/draws/{later['id']}", json={"published": True})
    editor.patch(f"/api/draws/{d2['id']}", json={"published": True})
    assert anon.get("/api/public/latest").json()["id"] == d2["id"]
    pub = [x["id"] for x in editor.get("/api/draws").json() if x["published"]]
    assert pub == [d2["id"]]
    # עדיין אי אפשר לערוך או לראות רשימה
    assert anon.get("/api/roster").status_code == 401
    assert anon.post("/api/draws", json={"target_date": "2026-12-20"}).status_code == 401


# ------------------------------------------------------------------ דגשים למסדר


def test_important_public_read_editor_write(editor):
    anon = editor.__class__(editor.app)
    areas = anon.get("/api/public/important").json()
    assert [a["name"] for a in areas] == ["חדר", "מגורים", "מתחם קמ״נים", "מתחם חוץ קמ״נים", "דק צוערים ורחבה", "כיתות", "גזרות שלישי"]
    assert all(a["text"] == "" and a["updated_at"] is None for a in areas)
    # בלי קוד אי אפשר לערוך
    assert anon.put("/api/important/room", json={"text": "x"}).status_code == 401
    r = editor.put("/api/important/room", json={"text": "  מיטות מסודרות  \nאין אבק על המדפים\n\n\n"})
    assert r.status_code == 200
    assert r.json()["text"] == "מיטות מסודרות\nאין אבק על המדפים" and r.json()["updated_at"]
    room = next(a for a in anon.get("/api/public/important").json() if a["key"] == "room")
    assert room["text"] == "מיטות מסודרות\nאין אבק על המדפים"
    # עדכון חוזר דורס, ומתחם לא קיים — 404
    editor.put("/api/important/room", json={"text": "רק זה"})
    assert anon.get("/api/public/important").json()[0]["text"] == "רק זה"
    assert editor.put("/api/important/nope", json={"text": "x"}).status_code == 404
    assert editor.put("/api/important/room", json={"text": "x" * 8001}).status_code == 422


def test_important_points_anyone_can_add_and_remove(editor):
    from app import api as api_mod

    api_mod._POINT_WRITES.clear()
    api_mod._POINT_WRITES_ALL.clear()
    anon = editor.__class__(editor.app)
    editor.put("/api/important/living", json={"text": "! הערה\nכללי\nמסדרונות:\nנציג עומד\n\nשירותים:\n3 גלילים"})
    url = "/api/public/important/living/points"
    # הוספה בסוף כותרת, בלי קוד
    r = anon.post(url, json={"text": "  - לנקות   מדרגות: ", "section": "מסדרונות"})
    assert r.status_code == 200, r.text
    assert r.json()["text"] == "! הערה\nכללי\nמסדרונות:\nנציג עומד\nלנקות מדרגות\n\nשירותים:\n3 גלילים"
    # הוספה לפני הכותרת הראשונה, ובמקום מסוים (ביטול מחיקה)
    anon.post(url, json={"text": "ראשון", "index": 0})
    t = anon.post(url, json={"text": "שני", "section": "שירותים"}).json()["text"]
    assert t.startswith("! הערה\nראשון\nכללי\n") and t.endswith("שירותים:\n3 גלילים\nשני")
    # כותרת שלא קיימת
    assert anon.post(url, json={"text": "x", "section": "אין"}).status_code == 409
    # הסרה — רק נקודות, לא כותרות או הערות
    r = anon.post(url + "/remove", json={"text": "נציג עומד", "section": "מסדרונות"})
    assert r.status_code == 200 and "נציג עומד" not in r.json()["text"]
    assert anon.post(url + "/remove", json={"text": "נציג עומד", "section": "מסדרונות"}).status_code == 404
    assert anon.post(url + "/remove", json={"text": "מסדרונות"}).status_code == 404
    assert anon.post(url + "/remove", json={"text": "הערה"}).status_code == 404
    # קלט לא תקין
    assert anon.post(url, json={"text": "   "}).status_code == 422
    assert anon.post(url, json={"text": "x" * 201}).status_code == 422
    assert anon.post("/api/public/important/nope/points", json={"text": "x"}).status_code == 404
    # מגבלת קצב
    for _ in range(api_mod.POINT_LIMIT_IP):
        last = anon.post(url, json={"text": "עוד"})
    assert last.status_code == 429
    api_mod._POINT_WRITES.clear()
    api_mod._POINT_WRITES_ALL.clear()


def test_room_girls_flag_and_gender_sector(editor):
    roster = editor.get("/api/roster").json()
    rooms = {r["name"]: r for r in roster["rooms"]}
    assert rooms["203"]["girls"] is True and rooms["110"]["girls"] is False
    r = editor.patch(f"/api/rooms/{rooms['110']['id']}", json={"name": "110", "girls": True})
    assert r.status_code == 200 and r.json()["girls"] is True
    r = editor.patch(f"/api/rooms/{rooms['110']['id']}", json={"name": "110 א"})
    assert r.json()["girls"] is True  # בלי girls — לא משתנה
    editor.patch(f"/api/rooms/{rooms['110']['id']}", json={"name": "110", "girls": False})
    sec = {x["name"]: x for x in roster["sectors"]}
    assert sec["מגורי בנים"]["gender"] == "m" and sec["מגורי בנות"]["gender"] == "f"
    # בנים/בנות רק לגזרה כללית
    r = editor.patch(f"/api/sectors/{sec['חדר']['id']}", json={"gender": "f"})
    assert r.json()["gender"] is None
    # הגרלה: מגורי בנות רק מחדר הבנות, מגורי בנים — אף אחת ממנו
    girls = {p["id"] for p in roster["people"] if p["room_id"] == rooms["203"]["id"]}
    d = _create(editor, seed=5, sectors=[
        {"sector_id": sec["מגורי בנות"]["id"], "cleaners": 3},
        {"sector_id": sec["מגורי בנים"]["id"], "cleaners": 4},
    ])
    gs = [a["person_id"] for a in d["assignments"] if a["sector_id"] == sec["מגורי בנות"]["id"]]
    bs = [a["person_id"] for a in d["assignments"] if a["sector_id"] == sec["מגורי בנים"]["id"]]
    assert len(gs) == 3 and set(gs) <= girls
    assert len(bs) == 4 and not set(bs) & girls
    assert d["violations"] == []
    assert next(x for x in d["sectors"] if x["id"] == sec["מגורי בנות"]["id"])["gender"] == "f"
    # החלפה ידנית של בן לגזרת בנות — אזהרה
    boy = next(pid for pid in d["free"] if pid not in girls)
    asg = [dict(a, person_id=boy) if a["person_id"] == gs[0] else a for a in d["assignments"]]
    r = editor.put(f"/api/draws/{d['id']}/state", json={"assignments": asg})
    assert r.status_code == 200, r.text
    d2 = r.json()
    assert any("מגורי בנות" in v for v in d2["violations"])
