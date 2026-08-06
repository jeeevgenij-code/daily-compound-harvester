import os
import json
from typing import Optional
from datetime import datetime, timedelta
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Depends, status, Request, Response
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi import BackgroundTasks

from pydantic import BaseModel, EmailStr
# KYC router (optional)
try:
    from modules.kyc import router as kyc_router
except Exception:
    kyc_router = None
import ccxt

# SQLAlchemy
from sqlalchemy import create_engine, Column, Integer, String, Boolean, DateTime, Text
from sqlalchemy.orm import declarative_base, sessionmaker, Session

# Auth
from passlib.context import CryptContext
from jose import jwt, JWTError

# SMTP
import smtplib
import ssl

# Config
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
FRONTEND_DIR = os.path.abspath(os.path.join(BASE_DIR, "../frontend"))

DATABASE_URL = os.environ.get("DATABASE_URL", f"sqlite:///{os.path.join(BASE_DIR, 'cms.db')}")
SECRET_KEY = os.environ.get("SECRET_KEY", "change-this-in-prod")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 1 day

# SMTP config
SMTP_HOST = os.environ.get("SMTP_HOST", "")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587") or 587)
SMTP_USER = os.environ.get("SMTP_USER", "")
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
EMAIL_FROM = os.environ.get("EMAIL_FROM", "noreply@example.com")

app = FastAPI(title="Daily Compound Harvester CMS", version="3.1.0")

# Static frontend
if os.path.exists(FRONTEND_DIR):
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")

# CORS (restrict in production)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register optional routers
if kyc_router is not None:
    app.include_router(kyc_router)

# DB
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")

# Models
class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(320), unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    is_admin = Column(Boolean, default=False)
    token_version = Column(Integer, default=0, nullable=False)  # invalidate old tokens by bumping
    created_at = Column(DateTime, default=datetime.utcnow)

class SiteConfig(Base):
    __tablename__ = "site_config"
    id = Column(Integer, primary_key=True)
    key = Column(String(100), unique=True, nullable=False)
    value = Column(Text, nullable=True)

class RevokedToken(Base):
    __tablename__ = "revoked_tokens"
    id = Column(Integer, primary_key=True)
    jti = Column(String(128), unique=True, nullable=False)
    revoked_at = Column(DateTime, default=datetime.utcnow)

class PasswordReset(Base):
    __tablename__ = "password_resets"
    id = Column(Integer, primary_key=True)
    email = Column(String(320), nullable=False, index=True)
    token = Column(String(128), unique=True, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    used = Column(Boolean, default=False)

Base.metadata.create_all(bind=engine)

# Schemas
class InstallConfig(BaseModel):
    site_language: str
    admin_email: EmailStr
    admin_password: str

class Token(BaseModel):
    access_token: str
    token_type: str

class LoginData(BaseModel):
    email: EmailStr
    password: str

class ChangePasswordData(BaseModel):
    current_password: str
    new_password: str

class PasswordResetRequest(BaseModel):
    email: EmailStr

class PasswordResetConfirm(BaseModel):
    token: str
    new_password: str

# Helpers
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password):
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    # add jti for revocation
    jti = str(uuid4())
    to_encode.update({"jti": jti})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt, jti

def get_user_by_email(db: Session, email: str):
    return db.query(User).filter(User.email == email).first()

def is_installed(db: Session):
    return db.query(SiteConfig).filter(SiteConfig.key == "installed").first() is not None

# Security headers middleware
@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    # Basic security headers — tune in production
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    # HSTS only when running HTTPS in production behind TLS
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response

# Pages
@app.get("/", response_class=HTMLResponse)
def root():
    db = next(get_db())
    if not is_installed(db):
        return RedirectResponse(url="/install")
    index_path = os.path.join(FRONTEND_DIR, "index.html")
    if os.path.exists(index_path):
        return open(index_path, "r", encoding="utf-8").read()
    return HTMLResponse("<h1>Index page missing</h1>")

@app.get("/install", response_class=HTMLResponse)
def install_page():
    db = next(get_db())
    if is_installed(db):
        return RedirectResponse(url="/")
    path = os.path.join(FRONTEND_DIR, "install.html")
    if os.path.exists(path):
        return open(path, "r", encoding="utf-8").read()
    return HTMLResponse("<h1>Install page missing</h1>")

@app.get("/login", response_class=HTMLResponse)
def login_page():
    path = os.path.join(FRONTEND_DIR, "login.html")
    if os.path.exists(path):
        return open(path, "r", encoding="utf-8").read()
    return HTMLResponse("<h1>Login page missing</h1>")

@app.get("/admin", response_class=HTMLResponse)
def admin_page():
    path = os.path.join(FRONTEND_DIR, "admin.html")
    if os.path.exists(path):
        return open(path, "r", encoding="utf-8").read()
    return HTMLResponse("<h1>Admin panel missing</h1>")

# Auth & installation APIs
@app.post("/api/install")
def perform_install(config: InstallConfig, db: Session = Depends(get_db)):
    if is_installed(db):
        raise HTTPException(status_code=400, detail="CMS already installed")
    if get_user_by_email(db, config.admin_email):
        raise HTTPException(status_code=400, detail="Email already exists")
    user = User(
        email=config.admin_email,
        hashed_password=get_password_hash(config.admin_password),
        is_admin=True
    )
    db.add(user)
    db.commit()
    db.add(SiteConfig(key="language", value=config.site_language))
    db.add(SiteConfig(key="installed", value=str(datetime.utcnow())))
    db.commit()
    return {"status":"success","message":"Installation completed and admin created"}

@app.post("/api/token", response_model=Token)
def login_for_access_token(form_data: LoginData, response: Response, db: Session = Depends(get_db)):
    user = get_user_by_email(db, form_data.email)
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Incorrect credentials")
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    token_payload = {"sub": user.email, "is_admin": user.is_admin, "token_version": user.token_version}
    token, jti = create_access_token(token_payload, expires_delta=access_token_expires)
    # Optionally save revoked tokens? here not needed — only revoke on logout/change password
    response.set_cookie(key="access_token", value=token, httponly=True, samesite="lax")
    return {"access_token": token, "token_type": "bearer"}

# Token validation helper — checks revocation and token_version
def _decode_and_validate_token(token: str, db: Session):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")
    jti = payload.get("jti")
    sub = payload.get("sub")
    if jti is None or sub is None:
        raise HTTPException(status_code=401, detail="Invalid token payload")
    # check revoked
    revoked = db.query(RevokedToken).filter(RevokedToken.jti == jti).first()
    if revoked:
        raise HTTPException(status_code=401, detail="Token revoked")
    # check user and token_version
    user = get_user_by_email(db, sub)
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    token_version = payload.get("token_version", 0)
    if user.token_version != token_version:
        raise HTTPException(status_code=401, detail="Token invalidated (version mismatch)")
    return payload, jti, user

# Dependency to get current user from cookie or header
def get_current_user(request: Request, db: Session = Depends(get_db)):
    token = None
    auth: Optional[str] = request.headers.get("Authorization")
    if auth and auth.lower().startswith("bearer "):
        token = auth.split(" ", 1)[1]
    if not token:
        token = request.cookies.get("access_token")
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    payload, jti, user = _decode_and_validate_token(token, db)
    return user

@app.post("/api/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    # revoke current token (jti)
    token = None
    auth: Optional[str] = request.headers.get("Authorization")
    if auth and auth.lower().startswith("bearer "):
        token = auth.split(" ", 1)[1]
    if not token:
        token = request.cookies.get("access_token")
    if not token:
        # Nothing to do, but return success
        response.delete_cookie("access_token")
        return {"status":"ok"}
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        response.delete_cookie("access_token")
        return {"status":"ok"}
    jti = payload.get("jti")
    if jti:
        # store revoked jti
        if not db.query(RevokedToken).filter(RevokedToken.jti == jti).first():
            db.add(RevokedToken(jti=jti))
            db.commit()
    response.delete_cookie("access_token")
    return {"status":"ok"}

@app.get("/api/me")
def api_me(current_user: User = Depends(get_current_user)):
    return {"email": current_user.email, "is_admin": current_user.is_admin}

# Change password (authenticated)
@app.post("/api/change-password")
def change_password(payload: ChangePasswordData, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not verify_password(payload.current_password, user.hashed_password):
        raise HTTPException(status_code=400, detail="Current password incorrect")
    user.hashed_password = get_password_hash(payload.new_password)
    user.token_version = (user.token_version or 0) + 1  # invalidate old tokens
    db.add(user)
    db.commit()
    return {"status":"ok", "message":"Password changed, old sessions invalidated."}

# Password reset: request (generates token and sends email in background)
def send_reset_email(to_email: str, token: str):
    """
    Простая реализация отправки письма по SMTP.
    В проде используйте проверенный сервис и шаблоны.
    """
    if not SMTP_HOST:
        # No SMTP configured — do nothing (for dev)
        print("SMTP not configured; reset token:", token)
        return

    reset_link = f"https://your-domain.example.com/password-reset?token={token}"
    subject = "Password reset request"
    body = f"Use the following link to reset your password (valid 1 hour):\n\n{reset_link}\n\nIf you didn't request this, ignore."

    message = f"From: {EMAIL_FROM}\r\nTo: {to_email}\r\nSubject: {subject}\r\n\r\n{body}"

    context = ssl.create_default_context()
    try:
        # Use STARTTLS
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.ehlo()
            if SMTP_PORT == 587:
                server.starttls(context=context)
            if SMTP_USER:
                server.login(SMTP_USER, SMTP_PASSWORD)
            server.sendmail(EMAIL_FROM, [to_email], message)
    except Exception as e:
        # Log error; do not reveal to user
        print("Failed to send reset email:", e)

@app.post("/api/password-reset/request")
def password_reset_request(req: PasswordResetRequest, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    user = get_user_by_email(db, req.email)
    # Always respond with generic message for privacy
    if not user:
        return {"status":"ok", "message":"If an account exists, a reset link will be sent."}
    token = str(uuid4())
    expires_at = datetime.utcnow() + timedelta(hours=1)
    pr = PasswordReset(email=req.email, token=token, expires_at=expires_at)
    db.add(pr)
    db.commit()
    # send email in background
    background_tasks.add_task(send_reset_email, req.email, token)
    return {"status":"ok", "message":"If an account exists, a reset link will be sent."}

@app.post("/api/password-reset/confirm")
def password_reset_confirm(req: PasswordResetConfirm, db: Session = Depends(get_db)):
    rec = db.query(PasswordReset).filter(PasswordReset.token == req.token).first()
    if not rec or rec.used or rec.expires_at < datetime.utcnow():
        raise HTTPException(status_code=400, detail="Invalid or expired token")
    user = get_user_by_email(db, rec.email)
    if not user:
        raise HTTPException(status_code=400, detail="User not found")
    user.hashed_password = get_password_hash(req.new_password)
    user.token_version = (user.token_version or 0) + 1  # invalidate old tokens
    db.add(user)
    rec.used = True
    db.add(rec)
    db.commit()
    return {"status":"ok", "message":"Password updated"}

# Translations endpoint (reads frontend/i18n/<lang>.json)
@app.get("/api/translations")
def get_translations(lang: str = "en"):
    i18n_path = os.path.join(FRONTEND_DIR, "i18n", f"{lang}.json")
    if os.path.exists(i18n_path):
        try:
            return JSONResponse(content=json.load(open(i18n_path, "r", encoding="utf-8")))
        except Exception:
            raise HTTPException(status_code=500, detail="Translation load error")
    raise HTTPException(status_code=404, detail="Translations not found")

# Top symbols (public)
@app.get("/api/top100-symbols")
def get_top_symbols():
    try:
        exchange = ccxt.binance()
        markets = exchange.load_markets()
        usdt_pairs = [symbol for symbol in markets if symbol.endswith('/USDT')][:100]
        return {"count": len(usdt_pairs), "symbols": usdt_pairs}
    except Exception:
        return {"symbols": ["BTC/USDT", "ETH/USDT", "SOL/USDT", "DOT/USDT"]}

# Example admin-only endpoint
@app.post("/api/admin/config")
def update_config(payload: dict, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="Admin required")
    for k, v in payload.items():
        rec = db.query(SiteConfig).filter(SiteConfig.key == k).first()
        if rec:
            rec.value = json.dumps(v) if isinstance(v, (dict, list)) else str(v)
        else:
            db.add(SiteConfig(key=k, value=json.dumps(v) if isinstance(v, (dict, list)) else str(v)))
    db.commit()
    return {"status": "ok"}

@app.get("/api/health")
def health():
    return {"status":"ok"}
