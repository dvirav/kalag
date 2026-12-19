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

## פריסה (הכול ב-Render)

1. **GitHub**: הקוד ב-https://github.com/dvirav/kalag (ענף main).
2. **Render**: New → Blueprint → בחר את ה-repo. Render קורא את `render.yaml` ויוצר שניים:
   - `misdar-db` — Postgres (Basic, Frankfurt, נגיש רק מהשירות). `DATABASE_URL` מתחבר אליו לבד.
   - `misdar` — השירות (Starter, Frankfurt).

   הוא מבקש רק את `EDIT_CODE` — קוד העריכה שלך, לפחות 6 תווים. `SECRET_KEY` נוצר אוטומטית.
3. בהעלאה הראשונה המיגרציות יוצרות את הטבלאות לבד.
4. אחרי שה-deploy ירוק: פתח את הכתובת ב-Safari באייפון → שתף → "הוסף למסך הבית".
5. במסך "רשימה והגדרות" → ייבוא: הדבק את הרשימה האמיתית.

## QR לדגשים למסדר

קובץ Word להדפסה (A4) עם QR לכל מתחם. סריקה פותחת את הדגשים של אותו מתחם (`/important/<מתחם>`).

```bash
cd tools/qr-posters && npm install
node make.js --base https://<הכתובת-של-האתר>.onrender.com
```

הקבצים נוצרים ב-`tools/qr-posters/out/`: Word ו-PNG לכל מתחם, ועוד `0 - כל המתחמים.docx` עם כל המתחמים, עמוד לכל אחד. אם הכתובת של האתר משתנה, צריך ליצור ולהדפיס אותם מחדש.
