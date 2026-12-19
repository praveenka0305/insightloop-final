
import hashlib
import hmac
import os
import re
import secrets
import smtplib
import sqlite3

from datetime import datetime, timedelta
from email.message import EmailMessage
from pathlib import Path

import jwt
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.middleware.base import BaseHTTPMiddleware


# =========================================================
# CONFIGURATION
# =========================================================

BASE = Path(__file__).resolve().parent
DB_PATH = BASE / "insightloop.db"

OTP_MINUTES = 5
OTP_MAX_REQUESTS = 3
OTP_WINDOW_MINUTES = 10
OTP_MAX_ATTEMPTS = 5


# =========================================================
# LOAD .ENV FILE
# =========================================================

def _load_env():
    env_file = BASE / ".env"

    if not env_file.exists():
        print("ERROR: .env file not found:", env_file)
        return

    for line in env_file.read_text(
        encoding="utf-8-sig"
    ).splitlines():

        line = line.strip()

        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)

        key = key.strip()
        value = value.strip().strip('"').strip("'")

        if key:
            os.environ[key] = value

    print("ENV FILE LOADED:", env_file)


_load_env()


# =========================================================
# SECRET KEY
# =========================================================

def _load_secret():
    secret = os.getenv("INSIGHTLOOP_SECRET")

    if secret:
        return secret

    secret_file = BASE / ".secret_key"

    if secret_file.exists():
        return secret_file.read_text().strip()

    secret = secrets.token_hex(32)
    secret_file.write_text(secret)

    return secret


SECRET = _load_secret()


# =========================================================
# DATABASE
# =========================================================

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_auth():
    conn = get_conn()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL DEFAULT '!',
            created_at TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS otps (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL,
            purpose TEXT NOT NULL,
            code_hash TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            used INTEGER NOT NULL DEFAULT 0,
            attempts INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS login_fails (
            email TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()


# =========================================================
# HELPERS
# =========================================================

def now():
    return datetime.utcnow()


EMAIL_RE = re.compile(
    r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
)


def clean_email(email):
    email = (email or "").strip().lower()

    if not EMAIL_RE.match(email):
        raise HTTPException(
            400,
            "Enter a valid email address"
        )

    return email


def check_allowed(email):
    allowed = [
        e.strip().lower()
        for e in os.getenv(
            "ALLOWED_EMAILS", ""
        ).split(",")
        if e.strip()
    ]

    if allowed and email not in allowed:
        raise HTTPException(
            403,
            "This email is not allowed to use InsightLoop"
        )


# =========================================================
# PASSWORD FUNCTIONS
# =========================================================

def hash_password(password):
    salt = secrets.token_bytes(16)

    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        salt,
        260_000
    )

    return salt.hex() + "$" + dk.hex()


def verify_password(password, stored):
    try:
        salt_hex, dk_hex = stored.split("$")

        dk = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode(),
            bytes.fromhex(salt_hex),
            260_000
        )

        return hmac.compare_digest(
            dk.hex(),
            dk_hex
        )

    except Exception:
        return False


def check_password_rules(password):
    if (
        len(password) < 8
        or not re.search(r"[A-Za-z]", password)
        or not re.search(r"\d", password)
    ):
        raise HTTPException(
            400,
            "Password must be at least 8 characters and include a letter and a number"
        )


# =========================================================
# OTP FUNCTIONS
# =========================================================

def _otp_hash(email, purpose, code):
    return hashlib.sha256(
        f"{SECRET}:{email}:{purpose}:{code}".encode()
    ).hexdigest()


def issue_otp(conn, email, purpose):

    since = (
        now() - timedelta(
            minutes=OTP_WINDOW_MINUTES
        )
    ).isoformat()

    count = conn.execute(
        """
        SELECT COUNT(*)
        FROM otps
        WHERE email=? AND purpose=? AND created_at>?
        """,
        (email, purpose, since)
    ).fetchone()[0]

    if count >= OTP_MAX_REQUESTS:
        raise HTTPException(
            429,
            "Too many code requests. Please wait 10 minutes and try again."
        )

    conn.execute(
        """
        UPDATE otps
        SET used=1
        WHERE email=? AND purpose=? AND used=0
        """,
        (email, purpose)
    )

    code = f"{secrets.randbelow(1000000):06d}"

    conn.execute(
        """
        INSERT INTO otps
        (email, purpose, code_hash, expires_at, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            email,
            purpose,
            _otp_hash(email, purpose, code),
            (
                now() + timedelta(
                    minutes=OTP_MINUTES
                )
            ).isoformat(),
            now().isoformat()
        )
    )

    conn.commit()

    return code


def check_otp(conn, email, purpose, code):

    code = (code or "").strip()

    row = conn.execute(
        """
        SELECT *
        FROM otps
        WHERE email=? AND purpose=? AND used=0
        ORDER BY id DESC
        LIMIT 1
        """,
        (email, purpose)
    ).fetchone()

    if not row:
        raise HTTPException(
            400,
            "Invalid or expired code. Request a new one."
        )

    if datetime.fromisoformat(
        row["expires_at"]
    ) < now():

        conn.execute(
            "UPDATE otps SET used=1 WHERE id=?",
            (row["id"],)
        )
        conn.commit()

        raise HTTPException(
            400,
            "This code has expired. Request a new one."
        )

    if row["attempts"] >= OTP_MAX_ATTEMPTS:

        conn.execute(
            "UPDATE otps SET used=1 WHERE id=?",
            (row["id"],)
        )
        conn.commit()

        raise HTTPException(
            400,
            "Too many wrong attempts. Request a new code."
        )

    if not hmac.compare_digest(
        _otp_hash(email, purpose, code),
        row["code_hash"]
    ):

        conn.execute(
            """
            UPDATE otps
            SET attempts=attempts+1
            WHERE id=?
            """,
            (row["id"],)
        )

        conn.commit()

        raise HTTPException(
            400,
            "Incorrect code"
        )

    conn.execute(
        "UPDATE otps SET used=1 WHERE id=?",
        (row["id"],)
    )

    conn.commit()


# =========================================================
# EMAIL SENDING - GMAIL SMTP
# =========================================================

def send_email(to, subject, body):

    host = os.getenv("SMTP_HOST")
    user = os.getenv("SMTP_USER", "")
    password = os.getenv("SMTP_PASS", "").replace(" ", "")
    port = int(os.getenv("SMTP_PORT", "587"))

    print("AUTH FILE:", __file__)
    print("ENV FILE EXISTS:", (BASE / ".env").exists())
    print("SMTP HOST:", host)
    print("SMTP USER:", user)
    print("SMTP PASSWORD EXISTS:", bool(password))

    if not host:
        print("SMTP is not configured. Email not sent.")
        return "console"

    if not user or not password:
        raise HTTPException(
            502,
            "SMTP_USER or SMTP_PASS is missing in backend/.env"
        )

    msg = EmailMessage()

    msg["From"] = os.getenv("SMTP_FROM") or user
    msg["To"] = to
    msg["Subject"] = subject

    msg.set_content(body)

    try:
        with smtplib.SMTP(
            host,
            port,
            timeout=20
        ) as server:

            server.ehlo()
            server.starttls()
            server.ehlo()

            server.login(user, password)
            server.send_message(msg)

        print("EMAIL SENT SUCCESSFULLY")

    except Exception as exc:

        print("SMTP ERROR:", repr(exc))

        raise HTTPException(
            502,
            "Could not send email. Check Gmail SMTP settings and App Password."
        )

    return "email"


# =========================================================
# USER AND JWT
# =========================================================

def make_token(user, remember):

    expiry = now() + (
        timedelta(days=30)
        if remember
        else timedelta(hours=12)
    )

    return jwt.encode(
        {
            "sub": user["email"],
            "uid": user["id"],
            "exp": expiry
        },
        SECRET,
        algorithm="HS256"
    )


def user_dict(user):
    return {
        "id": user["id"],
        "name": user["name"],
        "email": user["email"]
    }


def current_user(request):

    header = request.headers.get(
        "authorization", ""
    )

    if not header.startswith("Bearer "):
        raise HTTPException(
            401,
            "Not authenticated"
        )

    try:
        data = jwt.decode(
            header[7:],
            SECRET,
            algorithms=["HS256"]
        )

    except jwt.PyJWTError:
        raise HTTPException(
            401,
            "Session expired. Please log in again."
        )

    conn = get_conn()

    user = conn.execute(
        "SELECT * FROM users WHERE id=?",
        (data.get("uid"),)
    ).fetchone()

    conn.close()

    if not user:
        raise HTTPException(
            401,
            "Account not found"
        )

    return user


def _new_user(conn, email, password_hash="!"):

    name = re.sub(
        r"[._\-\d]+",
        " ",
        email.split("@")[0]
    ).strip().title() or "User"

    conn.execute(
        """
        INSERT INTO users
        (name, email, password_hash, created_at)
        VALUES (?, ?, ?, ?)
        """,
        (
            name,
            email,
            password_hash,
            now().isoformat()
        )
    )

    conn.commit()


# =========================================================
# AUTH MIDDLEWARE
# =========================================================

class AuthMiddleware(BaseHTTPMiddleware):

    OPEN = (
        "/auth/",
        "/docs",
        "/redoc",
        "/openapi.json"
    )

    async def dispatch(self, request, call_next):

        path = request.url.path

        if (
            request.method == "OPTIONS"
            or path == "/"
            or path.startswith(self.OPEN)
        ):
            return await call_next(request)

        header = request.headers.get(
            "authorization", ""
        )

        if not header.startswith("Bearer "):
            return JSONResponse(
                {"detail": "Not authenticated"},
                status_code=401
            )

        try:
            jwt.decode(
                header[7:],
                SECRET,
                algorithms=["HS256"]
            )

        except jwt.PyJWTError:
            return JSONResponse(
                {
                    "detail": "Session expired. Please log in again."
                },
                status_code=401
            )

        return await call_next(request)


# =========================================================
# API ROUTES
# =========================================================

router = APIRouter(
    prefix="/auth",
    tags=["auth"]
)


class SendCodeIn(BaseModel):
    email: str


class VerifyIn(BaseModel):
    email: str
    otp: str
    remember: bool = False


class PasswordLoginIn(BaseModel):
    email: str
    password: str
    remember: bool = False


class ResetIn(BaseModel):
    email: str
    otp: str
    new_password: str
    confirm_password: str


class ProfileIn(BaseModel):
    name: str


# ---------------------------------------------------------
# SEND LOGIN OTP
# ---------------------------------------------------------

@router.post("/send-code")
def send_code(body: SendCodeIn):

    email = clean_email(body.email)
    check_allowed(email)

    conn = get_conn()

    try:
        code = issue_otp(
            conn,
            email,
            "login"
        )
    finally:
        conn.close()

    delivery = send_email(
        email,
        f"Your InsightLoop code: {code}",
        (
            f"Your InsightLoop verification code is {code}\n\n"
            f"It expires in {OTP_MINUTES} minutes "
            "and can be used only once.\n"
            "If you did not try to log in, ignore this email."
        )
    )

    return {
        "otp_sent": True,
        "expires_in_minutes": OTP_MINUTES,
        "delivery": delivery
    }


# ---------------------------------------------------------
# VERIFY LOGIN OTP
# ---------------------------------------------------------

@router.post("/verify-otp")
def verify_otp(body: VerifyIn):

    email = clean_email(body.email)
    check_allowed(email)

    conn = get_conn()

    try:
        check_otp(
            conn,
            email,
            "login",
            body.otp
        )

        user = conn.execute(
            "SELECT * FROM users WHERE email=?",
            (email,)
        ).fetchone()

        if not user:
            _new_user(conn, email)

            user = conn.execute(
                "SELECT * FROM users WHERE email=?",
                (email,)
            ).fetchone()

    finally:
        conn.close()

    return {
        "token": make_token(user, body.remember),
        "user": user_dict(user)
    }


# ---------------------------------------------------------
# PASSWORD LOGIN
# ---------------------------------------------------------

@router.post("/login-password")
def login_password(body: PasswordLoginIn):

    email = clean_email(body.email)
    check_allowed(email)

    conn = get_conn()

    since = (
        now() - timedelta(
            minutes=OTP_WINDOW_MINUTES
        )
    ).isoformat()

    fails = conn.execute(
        """
        SELECT COUNT(*)
        FROM login_fails
        WHERE email=? AND created_at>?
        """,
        (email, since)
    ).fetchone()[0]

    if fails >= OTP_MAX_ATTEMPTS:
        conn.close()

        raise HTTPException(
            429,
            "Too many wrong passwords. Please wait 10 minutes or use email code."
        )

    user = conn.execute(
        "SELECT * FROM users WHERE email=?",
        (email,)
    ).fetchone()

    if user and user["password_hash"] == "!":
        conn.close()

        raise HTTPException(
            400,
            "No password set yet. Use email code or Forgot Password."
        )

    ok = (
        verify_password(
            body.password,
            user["password_hash"]
        )
        if user
        else False
    )

    if not ok:

        conn.execute(
            """
            INSERT INTO login_fails
            (email, created_at)
            VALUES (?, ?)
            """,
            (email, now().isoformat())
        )

        conn.commit()
        conn.close()

        raise HTTPException(
            401,
            "Invalid email or password"
        )

    conn.execute(
        "DELETE FROM login_fails WHERE email=?",
        (email,)
    )

    conn.commit()
    conn.close()

    return {
        "token": make_token(user, body.remember),
        "user": user_dict(user)
    }


# ---------------------------------------------------------
# FORGOT PASSWORD - SEND OTP
# ---------------------------------------------------------

@router.post("/forgot-password")
def forgot_password(body: SendCodeIn):

    email = clean_email(body.email)
    check_allowed(email)

    conn = get_conn()

    try:
        code = issue_otp(
            conn,
            email,
            "reset"
        )
    finally:
        conn.close()

    delivery = send_email(
        email,
        f"InsightLoop password reset code: {code}",
        (
            f"Your InsightLoop password reset code is {code}\n\n"
            f"It expires in {OTP_MINUTES} minutes "
            "and can be used only once.\n"
            "If you did not request this, ignore this email."
        )
    )

    return {
        "otp_sent": True,
        "expires_in_minutes": OTP_MINUTES,
        "delivery": delivery
    }


# ---------------------------------------------------------
# RESET PASSWORD
# ---------------------------------------------------------

@router.post("/reset-password")
def reset_password(body: ResetIn):

    email = clean_email(body.email)
    check_allowed(email)

    if body.new_password != body.confirm_password:
        raise HTTPException(
            400,
            "Passwords do not match"
        )

    check_password_rules(body.new_password)

    conn = get_conn()

    try:
        check_otp(
            conn,
            email,
            "reset",
            body.otp
        )

        user = conn.execute(
            "SELECT 1 FROM users WHERE email=?",
            (email,)
        ).fetchone()

        if user:

            conn.execute(
                """
                UPDATE users
                SET password_hash=?
                WHERE email=?
                """,
                (
                    hash_password(body.new_password),
                    email
                )
            )

        else:
            _new_user(
                conn,
                email,
                hash_password(body.new_password)
            )

        conn.execute(
            "DELETE FROM login_fails WHERE email=?",
            (email,)
        )

        conn.commit()

    finally:
        conn.close()

    return {
        "message": "Password saved. You can sign in now."
    }


# ---------------------------------------------------------
# CURRENT USER PROFILE
# ---------------------------------------------------------

@router.get("/me")
def me(request: Request):

    user = current_user(request)

    return user_dict(user)


@router.put("/me")
def update_me(body: ProfileIn, request: Request):

    user = current_user(request)

    name = body.name.strip()

    if len(name) < 2:
        raise HTTPException(
            400,
            "Enter your name"
        )

    conn = get_conn()

    try:
        conn.execute(
            "UPDATE users SET name=? WHERE id=?",
            (name, user["id"])
        )

        conn.commit()

        user = conn.execute(
            "SELECT * FROM users WHERE id=?",
            (user["id"],)
        ).fetchone()

    finally:
        conn.close()

    return user_dict(user)
