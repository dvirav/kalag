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

## Frontend

```bash
cd frontend
npm ci
npm run dev        # http://localhost:5173 (מעביר /api ל-8000)
npm run build      # ל-frontend/dist, ש-FastAPI מגיש
```

## פריסה (Render + Neon)

1. **Neon** (neon.com): פרויקט חדש, אזור Frankfurt. העתק את ה-connection string (`postgresql://…?sslmode=require`).
2. **GitHub**: repo **פרטי**, ודחוף אליו את הקוד.
3. **Render**: New → Blueprint → בחר את ה-repo. Render קורא את `render.yaml` ומבקש:
   - `DATABASE_URL` — המחרוזת מ-Neon.
   - `EDIT_CODE` — קוד העריכה שלך, לפחות 6 תווים. רק אתה יודע אותו.
   - `SECRET_KEY` נוצר אוטומטית.
4. אחרי שה-deploy ירוק: פתח את הכתובת ב-Safari באייפון → שתף → "הוסף למסך הבית".
5. במסך "רשימה והגדרות" → ייבוא: הדבק את הרשימה האמיתית.
