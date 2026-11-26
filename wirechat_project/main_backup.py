import datetime
import re
import hashlib
import secrets

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import create_engine, Column, String, Integer, ForeignKey
from sqlalchemy.orm import declarative_base, sessionmaker, Session


# ============================================================
# DATABASE
# ============================================================

DATABASE_URL = "sqlite:///./wirechat_secure.db"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}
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


# Create database tables
Base.metadata.create_all(bind=engine)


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
    password: str
    confirm_password: str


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

@app.get("/")
def home():

    return {
        "status": "success",
        "message": "Wirechat API is running"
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
    password = data.password
    confirm_password = data.confirm_password

    # Check name
    if not name:

        raise HTTPException(
            status_code=400,
            detail="Name cannot be empty."
        )

    # Check phone number
    if not phone_number_verification(phone):

        raise HTTPException(
            status_code=400,
            detail="Invalid phone number. Example: +2348012345678"
        )

    # Check password
    if len(password) < 6:

        raise HTTPException(
            status_code=400,
            detail="Password must be at least 6 characters."
        )

    # Check confirm password
    if password != confirm_password:

        raise HTTPException(
            status_code=400,
            detail="Passwords do not match."
        )

    # Check whether account already exists
    existing_user = (
        db.query(DBUser)
        .filter(DBUser.phone_num == phone)
        .first()
    )

    if existing_user:

        raise HTTPException(
            status_code=400,
            detail="This phone number is already registered."
        )

    # Hash password
    password_hash = hash_password(password)

    # Create user
    new_user = DBUser(
        phone_num=phone,
        name=name,
        password_hash=password_hash
    )

    db.add(new_user)
    db.commit()

    return {
        "status": "success",
        "message": f"Welcome to Wirechat, {name}!",
        "name": name,
        "phone": phone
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

    # Check password
    if not verify_password(
        data.password,
        user.password_hash
    ):

        raise HTTPException(
            status_code=401,
            detail="Incorrect password."
        )

    return {
        "status": "success",
        "message": "Login successful.",
        "name": user.name,
        "phone": user.phone_num
    }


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


    async def connect(
        self,
        phone_num: str,
        websocket: WebSocket
    ):

        await websocket.accept()

        self.active_connections[phone_num] = websocket


    def disconnect(
        self,
        phone_num: str
    ):

        if phone_num in self.active_connections:

            del self.active_connections[phone_num]


    async def send_direct_message(
        self,
        message: dict,
        receiver_phone: str
    ):

        if receiver_phone in self.active_connections:

            websocket = self.active_connections[
                receiver_phone
            ]

            await websocket.send_json(message)


manager = ConnectionManager()


# ============================================================
# WEBSOCKET CHAT
# ============================================================

@app.websocket("/ws/{phone_num}")
async def websocket_endpoint(
    websocket: WebSocket,
    phone_num: str
):

    db = SessionLocal()

    try:

        # Check user
        user = (
            db.query(DBUser)
            .filter(DBUser.phone_num == phone_num)
            .first()
        )

        if not user:

            await websocket.close(
                code=4004
            )

            return

        # Connect user
        await manager.connect(
            phone_num,
            websocket
        )

        print(
            f"User connected: {phone_num}"
        )

        while True:

            # Receive message
            data = await websocket.receive_json()

            receiver = str(
                data.get("receiver", "")
            ).strip()

            message_text = str(
                data.get("message", "")
            ).strip()

            # Ignore empty messages
            if not receiver or not message_text:

                continue

            # Check friendship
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
                    "error":
                    "You can only message your contacts."
                })

                continue

            # Time
            timestamp = datetime.datetime.now().strftime(
                "%Y-%m-%d %H:%M:%S"
            )

            # Save message
            new_message = DBMessage(
                sender=phone_num,
                receiver=receiver,
                message=message_text,
                timestamp=timestamp
            )

            db.add(new_message)
            db.commit()

            # Message data
            message_data = {
                "sender": phone_num,
                "receiver": receiver,
                "message": message_text,
                "time": timestamp
            }

            # Send to receiver
            await manager.send_direct_message(
                message_data,
                receiver
            )

            # Send back to sender
            await websocket.send_json(
                message_data
            )

    except WebSocketDisconnect:

        print(
            f"User disconnected: {phone_num}"
        )

        manager.disconnect(phone_num)

    except Exception as error:

        print(
            f"WebSocket error: {error}"
        )

        manager.disconnect(phone_num)

    finally:

        db.close()