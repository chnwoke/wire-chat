import datetime
import re
import hashlib
import secrets
import os
from pathlib import Path
import requests

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, Depends, Header, UploadFile, File, Form
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv
from sqlalchemy import create_engine, Column, String, Integer, ForeignKey, DateTime
from sqlalchemy.orm import declarative_base, sessionmaker, Session

load_dotenv()

TERMII_API_KEY = os.getenv("TERMII_API_KEY")
TERMII_BASE_URL = os.getenv(
    "TERMII_BASE_URL",
    "https://v4.api.termii.com"
)


# ============================================================
# RESEND EMAIL CONFIGURATION
# ============================================================

RESEND_API_KEY = os.getenv("RESEND_API_KEY")
RESEND_FROM_EMAIL = os.getenv(
    "RESEND_FROM_EMAIL",
    "onboarding@resend.dev"
)
RESEND_API_URL = "https://api.resend.com/emails"

# ============================================================
# DATABASE
# ============================================================

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./wirechat_secure.db"
)

# Support Render's PostgreSQL connection URL.
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace(
        "postgres://",
        "postgresql://",
        1
    )

# SQLite needs check_same_thread; PostgreSQL does not.
connect_args = (
    {"check_same_thread": False}
    if DATABASE_URL.startswith("sqlite")
    else {}
)

engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

Base = declarative_base()


# ============================================================
# FASTAPI APP
# ============================================================

app = FastAPI(title="Wirechat Secure API")


# ============================================================
# CORS
# ============================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================================
# TEMPORARY OTP STORAGE
# ============================================================

otp_storage = {}

# Development session store: token -> authenticated phone number.
# Sessions are cleared when the server restarts.



# ============================================================
# TERMII OTP FUNCTION
# ============================================================

def send_otp(phone_number: str):

    # Termii expects the phone number without "+"
    termii_phone = phone_number.replace("+", "")

    url = f"{TERMII_BASE_URL}/api/sms/otp/send"

    payload = {
        "api_key": TERMII_API_KEY,
        "message_type": "NUMERIC",
        "pin_type": "NUMERIC",
        "to": termii_phone,
        "from": "Wirechat",
        "channel": "generic",
        "pin_attempts": 3,
        "pin_time_to_live": 10,
        "pin_length": 6,
        "pin_placeholder": "< 123456 >",
        "message_text": "Your Wirechat verification code is < 123456 >"
    }

    response = requests.post(
        url,
        json=payload,
        timeout=15
    )

    if response.status_code != 200:
        
         print("TERMII STATUS:", response.status_code)
         print("TERMII ERROR:", response.text)
         
         raise HTTPException(
         status_code=502,
         detail=response.text
        
        )

    return response.json()
def send_email_verification_code(email: str, code: str):
    """Send a Wirechat email verification code using Resend."""

    if not RESEND_API_KEY:
        raise HTTPException(
            status_code=500,
            detail="Email service is not configured."
        )

    payload = {
        "from": RESEND_FROM_EMAIL,
        "to": [email],
        "subject": "Your Wirechat verification code",
        "html": (
            "<div style='font-family:Arial,sans-serif'>"
            "<h2>Verify your Wirechat email</h2>"
            f"<p>Your six-digit verification code is "
            f"<strong style='font-size:24px'>{code}</strong>.</p>"
            "<p>This code expires in 10 minutes. "
            "If you did not request it, you can ignore this email.</p>"
            "</div>"
        )
    }

    try:
        response = requests.post(
            RESEND_API_URL,
            headers={
                "Authorization": f"Bearer {RESEND_API_KEY}",
                "Content-Type": "application/json"
            },
            json=payload,
            timeout=15
        )
    except requests.RequestException:
        raise HTTPException(
            status_code=502,
            detail="Could not contact the email service. Please try again."
        )

    if not response.ok:
        print("Resend email request failed with status:", response.status_code)
        print("Resend error response:", response.text[:1000])

        raise HTTPException(
            status_code=502,
            detail="Email could not be sent. Check the backend terminal for the Resend error."
        )

    return response.json()


# ============================================================
# EMAIL VERIFICATION CODE STORAGE
# ============================================================

email_otp_storage = {}


# ============================================================
# DATABASE TABLES
# ============================================================

class DBUser(Base):
    __tablename__ = "users"

    phone_num = Column(
        String,
        primary_key=True,
        index=True
    )

    name = Column(
        String,
        nullable=False
    )

    password_hash = Column(
        String,
        nullable=False
    )

    phone_verified = Column(
        Integer,
        nullable=False,
        default=0
    )

    email = Column(
        String,
        nullable=True
    )

    email_verified = Column(
        Integer,
        nullable=False,
        default=0
    )

    bio = Column(
        String,
        nullable=False,
        default=""
    )

    profile_picture = Column(
        String,
        nullable=True
    )


class DBContact(Base):
    __tablename__ = "contacts"

    id = Column(
        Integer,
        primary_key=True,
        index=True,
        autoincrement=True
    )

    user_phone = Column(
        String,
        ForeignKey("users.phone_num"),
        nullable=False
    )

    friend_phone = Column(
        String,
        ForeignKey("users.phone_num"),
        nullable=False
    )


class DBMessage(Base):
    __tablename__ = "messages"

    id = Column(
        Integer,
        primary_key=True,
        index=True,
        autoincrement=True
    )

    sender = Column(
        String,
        ForeignKey("users.phone_num"),
        nullable=False
    )

    receiver = Column(
        String,
        ForeignKey("users.phone_num"),
        nullable=False
    )

    message = Column(
        String,
        nullable=False
    )

    timestamp = Column(
        String,
        nullable=False
    )


class DBSession(Base):
    __tablename__ = "user_sessions"

    token_hash = Column(
        String,
        primary_key=True,
        index=True
    )

    user_phone = Column(
        String,
        ForeignKey("users.phone_num"),
        nullable=False,
        index=True
    )

    created_at = Column(
        DateTime,
        nullable=False
    )

    expires_at = Column(
        DateTime,
        nullable=False,
        index=True
    )


# Create database tables
Base.metadata.create_all(bind=engine)

# Safely migrate existing SQLite databases.
# PostgreSQL creates its tables using the current SQLAlchemy models above.
if engine.dialect.name == "sqlite":
    from sqlalchemy import text

    with engine.begin() as connection:
        existing_columns = {
            row[1]
            for row in connection.execute(text("PRAGMA table_info(users)"))
        }
        migrations = {
            "email": "ALTER TABLE users ADD COLUMN email VARCHAR",
            "email_verified": (
                "ALTER TABLE users ADD COLUMN "
                "email_verified INTEGER NOT NULL DEFAULT 0"
            ),
            "bio": (
                "ALTER TABLE users ADD COLUMN "
                "bio VARCHAR NOT NULL DEFAULT ''"
            ),
            "profile_picture": (
                "ALTER TABLE users ADD COLUMN profile_picture VARCHAR"
            ),
        }
        for column_name, sql in migrations.items():
            if column_name not in existing_columns:
                connection.execute(text(sql))
                print(f"Database migration: added {column_name}")

        connection.execute(text(
            "CREATE UNIQUE INDEX IF NOT EXISTS "
            "ix_users_email_unique ON users(email)"
        ))
# ============================================================
# DATABASE CONNECTION
# ============================================================

def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


# ============================================================
# PASSWORD FUNCTIONS
# ============================================================

def hash_password(password: str) -> str:

    salt = secrets.token_hex(16)

    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        100000
    )

    return salt + "$" + password_hash.hex()


def verify_password(
    password: str,
    stored_password: str
) -> bool:

    try:

        salt, saved_hash = stored_password.split("$")

        password_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            100000
        )

        return secrets.compare_digest(
            password_hash.hex(),
            saved_hash
        )

    except Exception:

        return False


# ============================================================
# PYDANTIC MODELS
# ============================================================

class RegisterModel(BaseModel):

    name: str
    phone_num: str
    email: str
    password: str
    confirm_password: str


class VerifyEmailModel(BaseModel):

    email: str
    code: str


class LoginModel(BaseModel):

    phone_num: str
    password: str


class FriendModel(BaseModel):

    my_phone: str
    friend_phone: str


# ============================================================
# PHONE NUMBER VALIDATION
# ============================================================

def phone_number_verification(phone_num: str) -> bool:

    pattern = r"^\+[1-9]\d{6,14}$"

    return bool(
        re.match(pattern, phone_num)
    )


# ============================================================
# HOME PAGE
# ============================================================



@app.get("/wirechat-logo.svg")
def wirechat_logo():
    return FileResponse("wirechat-logo.svg", media_type="image/svg+xml")

@app.get("/")
def home():
    return FileResponse("index.html", media_type="text/html")


@app.get("/register", include_in_schema=False)
def register_page():
    return FileResponse("register.html", media_type="text/html")


@app.get("/verify-email", include_in_schema=False)
def verify_email_page():
    return FileResponse("verify-email.html", media_type="text/html")


@app.get("/forgot-password", include_in_schema=False)
def forgot_password_page():
    return FileResponse("forgot-password.html", media_type="text/html")


@app.get("/reset-password", include_in_schema=False)
def reset_password_page():
    return FileResponse("reset-password.html", media_type="text/html")


@app.get("/profile", include_in_schema=False)
def profile_page():
    return FileResponse("profile.html", media_type="text/html")


@app.get("/chat", include_in_schema=False)
def chat_page():
    return FileResponse("chat.html", media_type="text/html")


@app.get("/styles.css", include_in_schema=False)
def stylesheet():
    return FileResponse("styles.css", media_type="text/css")


@app.get("/js/{filename}", include_in_schema=False)
def javascript_file(filename: str):
    allowed_files = {
        "login.js",
        "register.js",
        "verify-email.js",
        "forgot-password.js",
        "reset-password.js",
        "profile.js",
    }

    if filename not in allowed_files:
        raise HTTPException(status_code=404, detail="JavaScript file not found.")

    return FileResponse(
        Path(__file__).parent / "js" / filename,
        media_type="application/javascript",
    )


# ============================================================
# SEND OTP
# ============================================================

class OTPRequest(BaseModel):
    phone_num: str


@app.post("/send-otp")
def send_otp_endpoint(data: OTPRequest):

    phone = data.phone_num.strip()

    # Check phone number format
    if not phone_number_verification(phone):
        raise HTTPException(
            status_code=400,
            detail="Invalid phone number. Example: +2348012345678"
        )

    # Send OTP through Termii
    result = send_otp(phone)

    # Save Termii response temporarily
    otp_storage[phone] = {
        "pin_id": result.get("pin_id"),
        "expires_at": datetime.datetime.now()
        + datetime.timedelta(minutes=10)
    }

    return {
        "status": "success",
        "message": "Verification code sent to your phone."
    }
class VerifyOTPRequest(BaseModel):
    phone_num: str
    pin: str


@app.post("/verify-otp")
def verify_otp(
    data: VerifyOTPRequest,
    db: Session = Depends(get_db)
):
    phone = data.phone_num.strip()
    pin = data.pin.strip()

    if not phone_number_verification(phone):
        raise HTTPException(
            status_code=400,
            detail="Invalid phone number."
        )

    if not pin:
        raise HTTPException(
            status_code=400,
            detail="Verification code cannot be empty."
        )

    user = (
        db.query(DBUser)
        .filter(DBUser.phone_num == phone)
        .first()
    )

    if not user:
        raise HTTPException(
            status_code=404,
            detail="Account not found."
        )

    if user.phone_verified == 1:
        return {
            "status": "success",
            "message": "Phone number is already verified."
        }

    otp_info = otp_storage.get(phone)

    if not otp_info:
        raise HTTPException(
            status_code=400,
            detail="No verification code found or the code has expired."
        )

    if datetime.datetime.now() > otp_info["expires_at"]:
        del otp_storage[phone]

        raise HTTPException(
            status_code=400,
            detail="Verification code has expired. Please request a new code."
        )

    url = f"{TERMII_BASE_URL}/api/sms/otp/verify"

    payload = {
        "api_key": TERMII_API_KEY,
        "pin_id": otp_info["pin_id"],
        "pin": pin
    }

    response = requests.post(
        url,
        json=payload,
        timeout=15
    )

    if response.status_code != 200:
        raise HTTPException(
            status_code=400,
            detail="Invalid verification code."
        )

    user.phone_verified = 1

    db.commit()

    del otp_storage[phone]

    return {
        "status": "success",
        "message": "Phone number verified successfully.",
        "phone": phone,
        "phone_verified": True
    }

# ============================================================
# REGISTER
# ============================================================

@app.post("/register")
def register_account(
    data: RegisterModel,
    db: Session = Depends(get_db)
):
    name = data.name.strip()
    phone = data.phone_num.strip()
    email = data.email.strip().lower()
    password = data.password
    confirm_password = data.confirm_password

    if not name:
        raise HTTPException(status_code=400, detail="Name cannot be empty.")

    if not phone_number_verification(phone):
        raise HTTPException(
            status_code=400,
            detail="Invalid phone number. Example: +2348012345678"
        )

    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(status_code=400, detail="Enter a valid email address.")

    if len(password) < 6:
        raise HTTPException(
            status_code=400,
            detail="Password must be at least 6 characters."
        )

    if password != confirm_password:
        raise HTTPException(status_code=400, detail="Passwords do not match.")

    existing_phone = (
        db.query(DBUser)
        .filter(DBUser.phone_num == phone)
        .first()
    )
    if existing_phone:
        raise HTTPException(
            status_code=400,
            detail="This phone number is already registered."
        )

    existing_email = (
        db.query(DBUser)
        .filter(DBUser.email == email)
        .first()
    )
    if existing_email:
        raise HTTPException(
            status_code=400,
            detail="This email address is already registered."
        )

    code = f"{secrets.randbelow(1_000_000):06d}"

    new_user = DBUser(
        phone_num=phone,
        name=name,
        password_hash=hash_password(password),
        phone_verified=0,
        email=email,
        email_verified=0
    )

    db.add(new_user)
    db.commit()

    try:
        send_email_verification_code(email, code)
    except Exception:
        db.delete(new_user)
        db.commit()
        raise

    email_otp_storage[email] = {
        "code": code,
        "expires_at": (
            datetime.datetime.now() + datetime.timedelta(minutes=10)
        )
    }

    return {
        "status": "success",
        "message": "Account created. Check your email for your six-digit verification code.",
        "name": name,
        "phone": phone,
        "email": email,
        "email_verified": False
    }


# ============================================================
# LOGIN
# ============================================================

@app.post("/login")
def login_account(
    data: LoginModel,
    db: Session = Depends(get_db)
):

    phone = data.phone_num.strip()

    # Find user
    user = (
        db.query(DBUser)
        .filter(DBUser.phone_num == phone)
        .first()
    )

    if not user:

        raise HTTPException(
            status_code=404,
            detail="Account not found. Please create an account first."
        )
    # REQUIRE EMAIL VERIFICATION
    if user.email_verified != 1:
        raise HTTPException(
            status_code=403,
            detail="Email address is not verified. Please verify your email before logging in."
        )

    # Check password
    if not verify_password(
        data.password,
        user.password_hash
    ):

        raise HTTPException(
            status_code=401,
            detail="Incorrect password."
        )

    # Issue a fresh session token and store only its SHA-256 hash.
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode()).hexdigest()

    now = datetime.datetime.utcnow()

    session_record = DBSession(
        token_hash=token_hash,
        user_phone=user.phone_num,
        created_at=now,
        expires_at=now + datetime.timedelta(days=7)
    )

    db.add(session_record)
    db.commit()

    return {
        "status": "success",
        "message": "Login successful.",
        "name": user.name,
        "phone": user.phone_num,
        "token": token
    }


# ============================================================
@app.post("/verify-email")
def verify_email(
    data: VerifyEmailModel,
    db: Session = Depends(get_db)
):
    email = data.email.strip().lower()
    code = data.code.strip()

    if not code.isdigit() or len(code) != 6:
        raise HTTPException(
            status_code=400,
            detail="Enter the six-digit verification code."
        )

    otp_info = email_otp_storage.get(email)
    if not otp_info:
        raise HTTPException(
            status_code=400,
            detail="No verification code found. Request a new code."
        )

    if datetime.datetime.now() > otp_info["expires_at"]:
        del email_otp_storage[email]
        raise HTTPException(
            status_code=400,
            detail="Verification code expired. Request a new code."
        )

    if not secrets.compare_digest(code, otp_info["code"]):
        raise HTTPException(
            status_code=400,
            detail="Incorrect verification code."
        )

    user = (
        db.query(DBUser)
        .filter(DBUser.email == email)
        .first()
    )

    if not user:
        raise HTTPException(
            status_code=404,
            detail="Account for this email was not found."
        )

    user.email_verified = 1
    db.commit()
    del email_otp_storage[email]

    return {
        "status": "success",
        "message": "Email verified successfully. You can now log in.",
        "email_verified": True,
        "phone": user.phone_num
    }



# ============================================================
# RESEND EMAIL VERIFICATION CODE
# ============================================================

class ResendEmailModel(BaseModel):
    email: str


@app.post("/resend-verification")
def resend_verification(
    data: ResendEmailModel,
    db: Session = Depends(get_db)
):
    email = data.email.strip().lower()

    user = (
        db.query(DBUser)
        .filter(DBUser.email == email)
        .first()
    )

    if not user:
        raise HTTPException(
            status_code=404,
            detail="Account for this email was not found."
        )

    if user.email_verified == 1:
        return {
            "status": "success",
            "message": "Email address is already verified."
        }

    code = f"{secrets.randbelow(1_000_000):06d}"

    # Send first; only store the new code if sending succeeds.
    send_email_verification_code(email, code)

    email_otp_storage[email] = {
        "code": code,
        "expires_at": (
            datetime.datetime.now()
            + datetime.timedelta(minutes=10)
        )
    }

    return {
        "status": "success",
        "message": "A new verification code has been sent to your email."
    }



# ============================================================
# PASSWORD RESET
# ============================================================

class ForgotPasswordModel(BaseModel):
    email: str


class ResetPasswordModel(BaseModel):
    email: str
    code: str
    new_password: str


password_reset_storage = {}


def send_password_reset_email(email: str, code: str):
    """Send a password-reset code using Resend."""

    if not RESEND_API_KEY:
        raise HTTPException(
            status_code=500,
            detail="Email service is not configured."
        )

    payload = {
        "from": RESEND_FROM_EMAIL,
        "to": [email],
        "subject": "Reset your Wirechat password",
        "html": (
            "<div style='font-family:Arial,sans-serif'>"
            "<h2>Wirechat password reset</h2>"
            "<p>Your password-reset code is "
            f"<strong style='font-size:24px'>{code}</strong>.</p>"
            "<p>This code expires in 10 minutes and can only be used once.</p>"
            "<p>If you did not request this reset, ignore this email.</p>"
            "</div>"
        )
    }

    try:
        response = requests.post(
            RESEND_API_URL,
            headers={
                "Authorization": f"Bearer {RESEND_API_KEY}",
                "Content-Type": "application/json"
            },
            json=payload,
            timeout=15
        )
    except requests.RequestException:
        raise HTTPException(
            status_code=502,
            detail="Could not contact the email service. Please try again."
        )

    if not response.ok:
        print("Resend password-reset error:", response.status_code)
        print("Resend response:", response.text[:1000])
        raise HTTPException(
            status_code=502,
            detail="Password-reset email could not be sent."
        )


@app.post("/forgot-password")
def forgot_password(
    data: ForgotPasswordModel,
    db: Session = Depends(get_db)
):
    email = data.email.strip().lower()

    user = (
        db.query(DBUser)
        .filter(DBUser.email == email)
        .first()
    )

    # Use the same response whether the account exists or not.
    # This helps prevent account-email discovery.
    if not user or user.email_verified != 1:
        return {
            "status": "success",
            "message": (
                "If a verified account exists for that email, "
                "a password-reset code will be sent."
            )
        }

    now = datetime.datetime.now()
    previous = password_reset_storage.get(email)

    # Basic resend cooldown: one request per 60 seconds.
    if previous and now < previous["last_sent_at"] + datetime.timedelta(seconds=60):
        raise HTTPException(
            status_code=429,
            detail="Please wait 60 seconds before requesting another reset code."
        )

    code = f"{secrets.randbelow(1_000_000):06d}"

    # Send first; store the code only after the email service accepts it.
    send_password_reset_email(email, code)

    password_reset_storage[email] = {
        "code": code,
        "expires_at": now + datetime.timedelta(minutes=10),
        "last_sent_at": now
    }

    return {
        "status": "success",
        "message": (
            "If a verified account exists for that email, "
            "a password-reset code will be sent."
        )
    }


@app.post("/reset-password")
def reset_password(
    data: ResetPasswordModel,
    db: Session = Depends(get_db)
):
    email = data.email.strip().lower()
    code = data.code.strip()
    new_password = data.new_password

    if not code.isdigit() or len(code) != 6:
        raise HTTPException(
            status_code=400,
            detail="Enter the six-digit password-reset code."
        )

    if len(new_password) < 8:
        raise HTTPException(
            status_code=400,
            detail="Your new password must contain at least 8 characters."
        )

    reset_info = password_reset_storage.get(email)

    if not reset_info:
        raise HTTPException(
            status_code=400,
            detail="No reset code found. Request a new code."
        )

    if datetime.datetime.now() > reset_info["expires_at"]:
        password_reset_storage.pop(email, None)
        raise HTTPException(
            status_code=400,
            detail="Reset code expired. Request a new code."
        )

    if not secrets.compare_digest(code, reset_info["code"]):
        raise HTTPException(
            status_code=400,
            detail="Incorrect reset code."
        )

    user = (
        db.query(DBUser)
        .filter(DBUser.email == email)
        .first()
    )

    if not user or user.email_verified != 1:
        password_reset_storage.pop(email, None)
        raise HTTPException(
            status_code=400,
            detail="Unable to reset this account. Request a new code."
        )

    user.password_hash = hash_password(new_password)
    db.commit()

    # A successful code cannot be reused.
    password_reset_storage.pop(email, None)

    return {
        "status": "success",
        "message": "Password reset successfully. You can now log in."
    }



# ============================================================
# USER PROFILE
# ============================================================

PROFILE_DIR = Path(__file__).parent / "uploads" / "profile_pictures"
PROFILE_DIR.mkdir(parents=True, exist_ok=True)

MAX_PROFILE_IMAGE_BYTES = 3 * 1024 * 1024


def get_authenticated_user(
    authorization: str | None,
    db: Session
):
    """Resolve the current user from a server-issued session token."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Please log in to access your profile."
        )

    token = authorization[7:].strip()
    token_hash = hashlib.sha256(token.encode()).hexdigest()

    session_record = (
        db.query(DBSession)
        .filter(DBSession.token_hash == token_hash)
        .first()
    )

    if not session_record:
        raise HTTPException(
            status_code=401,
            detail="Your session is invalid or expired. Please log in again."
        )

    if session_record.expires_at <= datetime.datetime.utcnow():
        db.delete(session_record)
        db.commit()
        raise HTTPException(
            status_code=401,
            detail="Your session has expired. Please log in again."
        )

    user = (
        db.query(DBUser)
        .filter(DBUser.phone_num == session_record.user_phone)
        .first()
    )

    if not user:
        db.delete(session_record)
        db.commit()
        raise HTTPException(status_code=401, detail="Account not found.")

    return user



@app.post("/logout")
def logout_account(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db)
):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Please log in to log out."
        )

    token = authorization[7:].strip()
    token_hash = hashlib.sha256(token.encode()).hexdigest()

    session_record = (
        db.query(DBSession)
        .filter(DBSession.token_hash == token_hash)
        .first()
    )

    if not session_record:
        raise HTTPException(
            status_code=401,
            detail="Session is invalid or already expired."
        )

    db.delete(session_record)
    db.commit()

    return {
        "status": "success",
        "message": "Logged out successfully."
    }


def profile_picture_url(user: DBUser):
    if not user.profile_picture:
        return None

    return f"/uploads/profile_pictures/{Path(user.profile_picture).name}"


@app.get("/api/profile/me")
def get_my_profile(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db)
):
    user = get_authenticated_user(authorization, db)

    return {
        "status": "success",
        "name": user.name,
        "phone": user.phone_num,
        "email": user.email,
        "bio": user.bio or "",
        "profile_picture": profile_picture_url(user)
    }


@app.put("/api/profile/me")
async def update_my_profile(
    bio: str = Form(default=""),
    name: str = Form(default=""),
    picture: UploadFile | None = File(default=None),
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db)
):
    user = get_authenticated_user(authorization, db)

    bio = bio.strip()
    name = name.strip()

    if not name:
        raise HTTPException(
            status_code=400,
            detail="Profile name cannot be empty."
        )

    if len(name) > 50:
        raise HTTPException(
            status_code=400,
            detail="Profile name must be 50 characters or fewer."
        )

    if len(bio) > 300:
        raise HTTPException(
            status_code=400,
            detail="Your bio must be 300 characters or fewer."
        )

    new_picture_path = None

    if picture and picture.filename:
        content = await picture.read(MAX_PROFILE_IMAGE_BYTES + 1)

        if len(content) > MAX_PROFILE_IMAGE_BYTES:
            raise HTTPException(
                status_code=413,
                detail="Profile pictures must be 3 MB or smaller."
            )

        # Validate file signatures instead of trusting the supplied filename.
        if content.startswith(b"\x89PNG\r\n\x1a\n"):
            extension = ".png"
        elif content.startswith(b"\xff\xd8\xff"):
            extension = ".jpg"
        elif (
            len(content) >= 12
            and content[:4] == b"RIFF"
            and content[8:12] == b"WEBP"
        ):
            extension = ".webp"
        else:
            raise HTTPException(
                status_code=400,
                detail="Use a valid JPEG, PNG, or WebP image."
            )

        filename = secrets.token_hex(16) + extension
        new_picture_path = PROFILE_DIR / filename

        try:
            new_picture_path.write_bytes(content)
        except OSError:
            raise HTTPException(
                status_code=500,
                detail="Could not save the profile picture."
            )

    old_picture_path = None

    if new_picture_path:
        if user.profile_picture:
            candidate = (Path(__file__).parent / user.profile_picture).resolve()
            allowed_dir = PROFILE_DIR.resolve()

            if candidate.parent == allowed_dir:
                old_picture_path = candidate

        user.profile_picture = str(
            new_picture_path.relative_to(Path(__file__).parent)
        )

    user.name = name
    user.bio = bio

    try:
        db.commit()
    except Exception:
        db.rollback()

        if new_picture_path and new_picture_path.exists():
            new_picture_path.unlink()

        raise HTTPException(
            status_code=500,
            detail="Could not save your profile changes."
        )

    # Delete the previous image only after the database update succeeds.
    if old_picture_path and old_picture_path.exists():
        try:
            old_picture_path.unlink()
        except OSError:
            pass

    return {
        "status": "success",
        "message": "Profile updated successfully.",
        "name": user.name,
        "phone": user.phone_num,
        "email": user.email,
        "bio": user.bio,
        "profile_picture": profile_picture_url(user)
    }


@app.get("/uploads/profile_pictures/{filename}", include_in_schema=False)
def serve_profile_picture(filename: str):
    # Only serve simple filenames from the profile-picture directory.
    if Path(filename).name != filename:
        raise HTTPException(status_code=404, detail="Picture not found.")

    candidate = PROFILE_DIR / filename

    if not candidate.is_file():
        raise HTTPException(status_code=404, detail="Picture not found.")

    extension = candidate.suffix.lower()
    media_types = {
        ".jpg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
    }

    if extension not in media_types:
        raise HTTPException(status_code=404, detail="Picture not found.")

    return FileResponse(candidate, media_type=media_types[extension])


# ============================================================

# ADD FRIEND
# ============================================================

@app.post("/add-friend")
def add_friend(
    data: FriendModel,
    db: Session = Depends(get_db)
):

    my_phone = data.my_phone.strip()
    friend_phone = data.friend_phone.strip()

    # Cannot add yourself
    if my_phone == friend_phone:

        raise HTTPException(
            status_code=400,
            detail="You cannot add yourself."
        )

    # Find current user
    me = (
        db.query(DBUser)
        .filter(DBUser.phone_num == my_phone)
        .first()
    )

    # Find friend
    friend = (
        db.query(DBUser)
        .filter(DBUser.phone_num == friend_phone)
        .first()
    )

    if not me:

        raise HTTPException(
            status_code=404,
            detail="Your account was not found."
        )

    if not friend:

        raise HTTPException(
            status_code=404,
            detail="Friend's account was not found."
        )

    # Check whether already friends
    existing_contact = (
        db.query(DBContact)
        .filter(
            DBContact.user_phone == my_phone,
            DBContact.friend_phone == friend_phone
        )
        .first()
    )

    if existing_contact:

        raise HTTPException(
            status_code=400,
            detail="This user is already in your contacts."
        )

    # Create first direction
    contact_one = DBContact(
        user_phone=my_phone,
        friend_phone=friend_phone
    )

    # Create second direction
    contact_two = DBContact(
        user_phone=friend_phone,
        friend_phone=my_phone
    )

    db.add(contact_one)
    db.add(contact_two)

    db.commit()

    return {
        "status": "success",
        "message": f"{friend.name} was added successfully."
    }


# ============================================================
# CHAT HISTORY
# ============================================================

@app.get("/chat-history")
def chat_history(
    my_phone: str,
    friend_phone: str,
    db: Session = Depends(get_db)
):

    my_phone = my_phone.strip()
    friend_phone = friend_phone.strip()

    # Check friend exists
    friend = (
        db.query(DBUser)
        .filter(DBUser.phone_num == friend_phone)
        .first()
    )

    if not friend:

        raise HTTPException(
            status_code=404,
            detail="Friend not found."
        )

    # Get messages in both directions
    messages = (
        db.query(DBMessage)
        .filter(
            (
                (DBMessage.sender == my_phone)
                &
                (DBMessage.receiver == friend_phone)
            )
            |
            (
                (DBMessage.sender == friend_phone)
                &
                (DBMessage.receiver == my_phone)
            )
        )
        .order_by(DBMessage.id.asc())
        .all()
    )

    history = []

    for message in messages:

        history.append({
            "sender": message.sender,
            "receiver": message.receiver,
            "message": message.message,
            "time": message.timestamp
        })

    return {
        "chat_with": friend.name,
        "history": history
    }


# ============================================================
# WEBSOCKET CONNECTION MANAGER
# ============================================================

class ConnectionManager:

    def __init__(self):
        self.active_connections = {}

    async def connect(self, phone_num: str, websocket: WebSocket):
        await websocket.accept()

        if phone_num not in self.active_connections:
            self.active_connections[phone_num] = set()

        was_offline = not self.active_connections[phone_num]
        self.active_connections[phone_num].add(websocket)

        return was_offline

    def disconnect(self, phone_num: str, websocket: WebSocket):
        connections = self.active_connections.get(phone_num)

        if not connections:
            return False

        connections.discard(websocket)

        if not connections:
            del self.active_connections[phone_num]
            return True

        return False

    def is_online(self, phone_num: str) -> bool:
        return bool(self.active_connections.get(phone_num))

    async def send_direct_message(self, message: dict, receiver_phone: str):
        connections = self.active_connections.get(receiver_phone, set())

        for websocket in list(connections):
            try:
                await websocket.send_json(message)
            except Exception as error:
                print(f"Message delivery error: {error}")


manager = ConnectionManager()


# ============================================================
# WEBSOCKET CHAT
# ============================================================

@app.get("/presence/{phone_num}")
def check_presence(
    phone_num: str,
    viewer: str,
    db: Session = Depends(get_db)
):
    contact = (
        db.query(DBContact)
        .filter(
            DBContact.user_phone == viewer,
            DBContact.friend_phone == phone_num
        )
        .first()
    )

    if not contact:
        raise HTTPException(
            status_code=403,
            detail="You can only check the status of your contacts."
        )

    return {
        "phone": phone_num,
        "status": "online" if manager.is_online(phone_num) else "offline"
    }


@app.websocket("/ws/{phone_num}")
async def websocket_endpoint(
    websocket: WebSocket,
    phone_num: str,
    token: str | None = None
):
    db = SessionLocal()

    try:
        # Authenticate the WebSocket using a persistent database session.
        if not token:
            await websocket.close(code=4401)
            return

        token_hash = hashlib.sha256(token.encode()).hexdigest()

        session_record = (
            db.query(DBSession)
            .filter(DBSession.token_hash == token_hash)
            .first()
        )

        if not session_record:
            await websocket.close(code=4401)
            return

        if session_record.expires_at <= datetime.datetime.utcnow():
            db.delete(session_record)
            db.commit()
            await websocket.close(code=4401)
            return

        if session_record.user_phone != phone_num:
            await websocket.close(code=4403)
            return

        user = (
            db.query(DBUser)
            .filter(DBUser.phone_num == session_record.user_phone)
            .first()
        )

        if not user:
            db.delete(session_record)
            db.commit()
            await websocket.close(code=4404)
            return

        was_offline = await manager.connect(phone_num, websocket)

        print(f"User connected: {phone_num}")

        if was_offline:
            contacts = (
                db.query(DBContact)
                .filter(DBContact.user_phone == phone_num)
                .all()
            )

            for contact in contacts:
                await manager.send_direct_message(
                    {
                        "type": "presence",
                        "phone": phone_num,
                        "status": "online"
                    },
                    contact.friend_phone
                )

        while True:
            data = await websocket.receive_json()

            # HANDLE TYPING EVENTS
            event_type = data.get("type")

            if event_type in ("typing_start", "typing_stop"):
                receiver = str(data.get("receiver", "")).strip()

                friendship = (
                    db.query(DBContact)
                    .filter(
                        DBContact.user_phone == phone_num,
                        DBContact.friend_phone == receiver
                    )
                    .first()
                )

                if friendship:
                    await manager.send_direct_message(
                        {
                            "type": "typing",
                            "sender": phone_num,
                            "status": (
                                "typing"
                                if event_type == "typing_start"
                                else "stopped"
                            )
                        },
                        receiver
                    )

                continue


            receiver = str(data.get("receiver", "")).strip()
            message_text = str(data.get("message", "")).strip()

            if not receiver or not message_text:
                continue

            friendship = (
                db.query(DBContact)
                .filter(
                    DBContact.user_phone == phone_num,
                    DBContact.friend_phone == receiver
                )
                .first()
            )

            if not friendship:
                await websocket.send_json({
                    "error": "You can only message your contacts."
                })
                continue

            timestamp = datetime.datetime.now().strftime(
                "%Y-%m-%d %H:%M:%S"
            )

            new_message = DBMessage(
                sender=phone_num,
                receiver=receiver,
                message=message_text,
                timestamp=timestamp
            )

            db.add(new_message)
            db.commit()

            message_data = {
                "type": "message",
                "sender": phone_num,
                "receiver": receiver,
                "message": message_text,
                "time": timestamp
            }

            await manager.send_direct_message(message_data, receiver)
            await websocket.send_json(message_data)

    except WebSocketDisconnect:
        print(f"User disconnected: {phone_num}")

    except Exception as error:
        print(f"WebSocket error: {error}")

    finally:
        went_offline = manager.disconnect(phone_num, websocket)

        if went_offline:
            contacts = (
                db.query(DBContact)
                .filter(DBContact.user_phone == phone_num)
                .all()
            )

            for contact in contacts:
                await manager.send_direct_message(
                    {
                        "type": "presence",
                        "phone": phone_num,
                        "status": "offline"
                    },
                    contact.friend_phone
                )

        db.close()
