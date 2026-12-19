"""הרשאות: קוד עריכה אחד → cookie חתום לתקופה ארוכה. בלי חשבונות משתמשים."""

from __future__ import annotations

import hmac
import time
from collections import defaultdict, deque

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from pydantic import BaseModel

from .config import get_settings

COOKIE = "misdar_edit"
router = APIRouter()

# rate limit פשוט בזיכרון: עד 5 ניסיונות כושלים ל-IP ב-10 דקות, ועד 20 בסך הכל.
# המגבלה הכוללת חוסמת גם מי שמזייף כתובות (X-Forwarded-For נשלט ע"י הלקוח).
# מכשירים שכבר מחוברים לא מושפעים — ה-cookie שלהם תקף.
_FAILS: dict[str, deque] = defaultdict(deque)
_ALL_FAILS: deque = deque()
MAX_FAILS = 5
MAX_FAILS_TOTAL = 20
MIN_CODE_LEN = 6
WINDOW = 600


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(get_settings().secret_key, salt="misdar-edit")


def _client_ip(request: Request) -> str:
    """הכתובת שהפרוקסי של Render הוסיף — הערך האחרון. הערכים שלפניו באים מהלקוח
    ואפשר לזייף אותם (וכך לעקוף את המגבלה לכל IP)."""
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        last = fwd.split(",")[-1].strip()
        if last:
            return last
    return request.client.host if request.client else "?"


def _prune(q: deque, now: float) -> None:
    while q and now - q[0] > WINDOW:
        q.popleft()


def is_editor(request: Request) -> bool:
    tok = request.cookies.get(COOKIE)
    if not tok:
        return False
    st = get_settings()
    try:
        data = _serializer().loads(tok, max_age=st.cookie_days * 86400)
    except (BadSignature, SignatureExpired):
        return False
    return isinstance(data, dict) and data.get("edit") is True and data.get("v") == _epoch()


def _epoch() -> int:
    """גרסת ההתחברות. העלאה שלה מנתקת את כל המכשירים שהתחברו לפני כן."""
    from . import models as m
    from .db import SessionLocal

    with SessionLocal() as db:
        row = db.get(m.Setting, "session_epoch")
        return int(row.value) if row and row.value is not None else 0


def _set_cookie(response: Response, epoch: int) -> None:
    st = get_settings()
    response.set_cookie(
        COOKIE,
        _serializer().dumps({"edit": True, "v": epoch}),
        max_age=st.cookie_days * 86400,
        httponly=True,
        secure=st.cookie_secure,
        samesite="lax",
        path="/",
    )


def require_editor(request: Request) -> None:
    if not is_editor(request):
        raise HTTPException(401, "נדרש קוד עריכה")


class AuthIn(BaseModel):
    code: str


@router.post("/auth")
def login(body: AuthIn, request: Request, response: Response):
    st = get_settings()
    ip = _client_ip(request)
    now = time.time()
    for k in [k for k, v in _FAILS.items() if not v or now - v[-1] > WINDOW]:
        del _FAILS[k]  # שהמילון לא יגדל בלי סוף
    q = _FAILS[ip]
    _prune(q, now)
    _prune(_ALL_FAILS, now)
    for qq, limit in ((q, MAX_FAILS), (_ALL_FAILS, MAX_FAILS_TOTAL)):
        if len(qq) >= limit:
            wait = int(WINDOW - (now - qq[-limit])) // 60 + 1
            raise HTTPException(429, f"יותר מדי ניסיונות. נסה שוב בעוד {wait} דקות")
    if not st.edit_code:
        raise HTTPException(503, "קוד עריכה לא הוגדר בשרת (EDIT_CODE)")
    if st.is_prod and len(st.edit_code) < MIN_CODE_LEN:
        raise HTTPException(503, f"קוד העריכה בשרת קצר מדי (לפחות {MIN_CODE_LEN} תווים)")
    if not hmac.compare_digest(body.code.strip().encode(), st.edit_code.encode()):
        q.append(now)
        _ALL_FAILS.append(now)
        raise HTTPException(401, "קוד שגוי")
    q.clear()
    _set_cookie(response, _epoch())
    return {"editor": True}


@router.post("/auth/revoke-others")
def revoke_others(request: Request, response: Response):
    """מנתק את כל המכשירים האחרים. המכשיר הנוכחי נשאר מחובר."""
    require_editor(request)
    from . import models as m
    from .db import SessionLocal

    with SessionLocal() as db:
        row = db.get(m.Setting, "session_epoch")
        new = (int(row.value) if row and row.value is not None else 0) + 1
        if row is None:
            db.add(m.Setting(key="session_epoch", value=new))
        else:
            row.value = new
        db.commit()
    _set_cookie(response, new)
    return {"editor": True}


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(COOKIE, path="/")
    return {"editor": False}


@router.get("/me")
def me(request: Request):
    return {"editor": is_editor(request)}


editor = Depends(require_editor)
