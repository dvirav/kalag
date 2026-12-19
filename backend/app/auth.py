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

# rate limit פשוט בזיכרון: עד 5 ניסיונות כושלים ל-IP ב-10 דקות
_FAILS: dict[str, deque] = defaultdict(deque)
MAX_FAILS = 5
WINDOW = 600


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(get_settings().secret_key, salt="misdar-edit")


def _client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else "?"


def is_editor(request: Request) -> bool:
    tok = request.cookies.get(COOKIE)
    if not tok:
        return False
    st = get_settings()
    try:
        data = _serializer().loads(tok, max_age=st.cookie_days * 86400)
    except (BadSignature, SignatureExpired):
        return False
    return data == {"edit": True}


def require_editor(request: Request) -> None:
    if not is_editor(request):
        raise HTTPException(401, "נדרש קוד עריכה")


class AuthIn(BaseModel):
    code: str


@router.post("/auth")
def login(body: AuthIn, request: Request, response: Response):
    st = get_settings()
    ip = _client_ip(request)
    q = _FAILS[ip]
    now = time.time()
    while q and now - q[0] > WINDOW:
        q.popleft()
    if len(q) >= MAX_FAILS:
        wait = int(WINDOW - (now - q[0])) // 60 + 1
        raise HTTPException(429, f"יותר מדי ניסיונות. נסה שוב בעוד {wait} דקות")
    if not st.edit_code:
        raise HTTPException(503, "קוד עריכה לא הוגדר בשרת (EDIT_CODE)")
    if not hmac.compare_digest(body.code.strip().encode(), st.edit_code.encode()):
        q.append(now)
        raise HTTPException(401, "קוד שגוי")
    q.clear()
    response.set_cookie(
        COOKIE,
        _serializer().dumps({"edit": True}),
        max_age=st.cookie_days * 86400,
        httponly=True,
        secure=st.cookie_secure,
        samesite="lax",
        path="/",
    )
    return {"editor": True}


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(COOKIE, path="/")
    return {"editor": False}


@router.get("/me")
def me(request: Request):
    return {"editor": is_editor(request)}


editor = Depends(require_editor)
