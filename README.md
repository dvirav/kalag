# מסדר

שיבוץ צוערים לגזרות ניקיון למסדר. המפרט: [misdar-app-spec.md](misdar-app-spec.md) · החלטות: [DECISIONS.md](DECISIONS.md)

## פיתוח מקומי

```bash
cd backend
python3 -m venv --without-pip .venv            # במכונה הזו אין ensurepip
python3 -m pip --python .venv/bin/python install -r requirements-dev.txt
.venv/bin/alembic upgrade head                 # SQLite ב-backend/data/misdar.db
.venv/bin/python -m app.bootstrap --fake       # 47 צוערים פיקטיביים
.venv/bin/uvicorn app.main:app --reload        # http://localhost:8000/api/docs  (קוד בפיתוח: 1234)
.venv/bin/python -m pytest -q
```

משתני סביבה: `DATABASE_URL`, `EDIT_CODE`, `SECRET_KEY`, `APP_ENV=prod`.

**אין להכניס שמות אמיתיים ל-repo.** הרשימה האמיתית נכנסת רק דרך מסך הייבוא.
