import time
import uuid
from datetime import datetime, timezone
from sqlalchemy import (create_engine, event, String, Text, BigInteger, Integer, Column,
                        ForeignKey, UniqueConstraint, JSON, Boolean, Index)
from sqlalchemy.orm import declarative_base, sessionmaker
from .config import DB

def now():
    return int(time.time())

def iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat() if ts else None

def uid():
    return uuid.uuid4().hex

def pk():
    return Column(String(32), primary_key=True, default=uid)

def ref(table, nullable=False):
    return Column(String(32), ForeignKey(table + ".id"), nullable=nullable, index=True)

def stamp():
    return Column(BigInteger, nullable=False, default=now)

Base = declarative_base()
engine = create_engine(DB, pool_pre_ping=True, hide_parameters=True, connect_args=(
    {"check_same_thread": False, "timeout": 25} if DB.startswith("sqlite") else {}))
Session = sessionmaker(engine, expire_on_commit=False)

if DB.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def sqlite_config(conn, _):
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA journal_mode=WAL")

class User(Base):
    __tablename__ = "users"
    id = pk()
    name = Column(Text, nullable=False)
    email = Column(String(254), unique=True, nullable=False)
    password = Column(Text, nullable=False)

class Workspace(Base):
    __tablename__ = "workspaces"
    id = pk()
    name = Column(Text, nullable=False)

class Member(Base):
    __tablename__ = "workspace_members"
    id = pk()
    workspace = ref("workspaces")
    user = ref("users")
    role = Column(String(12), nullable=False)
    __table_args__ = (UniqueConstraint("workspace", "user"),)

class Login(Base):
    __tablename__ = "sessions"
    id = Column(String(64), primary_key=True)
    user = ref("users")
    workspace = ref("workspaces")
    expires = stamp()

class State(Base):
    __tablename__ = "oauth_states"
    id = Column(String(64), primary_key=True)
    session = Column(String(64), nullable=False)
    user = ref("users")
    workspace = ref("workspaces")
    org = Column(Boolean, default=False)
    target = Column(String(32))
    expires = stamp()
    pending = Column(Text)

class Account(Base):
    __tablename__ = "social_accounts"
    id = pk()
    workspace = ref("workspaces")
    provider = Column(String(20), default="linkedin")
    instagram_subject = Column(String(64), nullable=True)
    urn = Column(String(150), nullable=False)
    name = Column(Text, nullable=False)
    photo = Column(Text)
    org = Column(Boolean, default=False)
    connected = stamp()
    expires = stamp()
    scope = Column(Text)
    credentials = Column(Text)
    revoked = Column(Boolean, default=False)
    __table_args__ = (UniqueConstraint("workspace", "provider", "urn"),)

class Post(Base):
    __tablename__ = "posts"
    id = pk()
    workspace = ref("workspaces")
    author = ref("users")
    account = ref("social_accounts", True)
    platform = Column(String(20), nullable=False, default="linkedin", server_default="linkedin")
    body = Column(Text, default="")
    media = Column(JSON, default=list)
    status = Column(String(30), default="DRAFT")
    created = stamp()
    updated = stamp()
    scheduled = Column(BigInteger)
    published = Column(BigInteger)
    claim = Column(String(32))
    revision = Column(Integer, default=1, nullable=False)
    urn = Column(Text)
    url = Column(Text)
    error = Column(Text)
    generated = Column(Boolean, default=False)
    deleted = Column(Boolean, default=False)
    __table_args__ = (Index("due_posts", "status", "scheduled"),)

class Media(Base):
    __tablename__ = "post_media"
    id = pk()
    workspace = ref("workspaces")
    name = Column(Text)
    kind = Column(String(16))
    mime = Column(String(50))
    size = Column(BigInteger)
    created = stamp()

class Attempt(Base):
    __tablename__ = "publishing_attempts"
    id = pk()
    workspace = ref("workspaces")
    post = ref("posts")
    account = ref("social_accounts")
    started = stamp()
    finished = Column(BigInteger)
    status = Column(String(30))
    code = Column(Integer)
    detail = Column(Text)

class Key(Base):
    __tablename__ = "api_keys"
    id = pk()
    workspace = ref("workspaces")
    user = ref("users")
    name = Column(Text)
    scopes = Column(JSON)
    digest = Column(String(64), unique=True)
    expires = stamp()
    used = Column(BigInteger)

class Audit(Base):
    __tablename__ = "audit_logs"
    id = pk()
    workspace = ref("workspaces")
    user = ref("users", True)
    action = Column(String(80))
    target = Column(String(100))
    created = stamp()

class Automation(Base):
    __tablename__ = "automations"
    id = pk()
    workspace = ref("workspaces")
    user = ref("users")
    brief = Column(Text)
    platform = Column(String(20), nullable=False, default="linkedin", server_default="linkedin")
    hour = Column(String(5))
    weekdays = Column(JSON)
    enabled = Column(Boolean, default=True)
    due = Column(BigInteger, index=True)
    result = Column(Text)
    last_post = Column(String(32))

class Hook(Base):
    __tablename__ = "webhooks"
    id = pk()
    workspace = ref("workspaces")
    endpoint = Column(Text)
    secret = Column(Text)

class Event(Base):
    __tablename__ = "webhook_events"
    id = pk()
    workspace = ref("workspaces")
    hook = Column(String(32))
    payload = Column(JSON)
    status = Column(String(16), default="PENDING")
    created = stamp()
