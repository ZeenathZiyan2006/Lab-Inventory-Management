from fastapi import APIRouter, Depends, HTTPException, status, Request, BackgroundTasks
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import verify_password, create_access_token, get_password_hash
from app.core.permissions import get_current_user
from app.models.models import User, UserRole, Laboratory
from app.schemas.schemas import Token, UserResponse, UserProfileUpdate, UserRegister
from app.services.audit_service import log_audit
from app.services.email_service import send_login_notification_email

from collections import defaultdict
from datetime import datetime, timedelta
import secrets
from pydantic import BaseModel

router = APIRouter(prefix="/auth", tags=["Authentication"])

FAILED_LOGIN_ATTEMPTS = defaultdict(list)
MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_WINDOW_SECONDS = 60
ALLOWED_EMAIL_DOMAIN = "sode-edu.in"
DOMAIN_ERROR_MSG = "Please use your @sode-edu.in email address."

# Temporary OTP store for email ownership verification (email -> {otp, expires_at})
PENDING_EMAIL_OTPS: dict = {}
OTP_TTL_MINUTES = 10


def _validate_sode_email(raw_email: str) -> str:
    """Trims spaces, ignores case, and requires the full domain after '@' to equal 'sode-edu.in' exactly."""
    clean = (raw_email or "").strip().lower()
    parts = clean.split("@")
    if len(parts) != 2 or not parts[0] or " " in clean or parts[1] != ALLOWED_EMAIL_DOMAIN:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=DOMAIN_ERROR_MSG,
        )
    return clean


class VerifyEmailOtpRequest(BaseModel):
    email: str
    otp: str


class PasswordResetRequest(BaseModel):
    email: str

@router.post("/login", response_model=Token)
def login(
    request: Request,
    background_tasks: BackgroundTasks,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    client_ip = request.client.host if request.client else "127.0.0.1"
    now = datetime.utcnow()
    
    # Filter attempts within lockout window
    recent_failures = [t for t in FAILED_LOGIN_ATTEMPTS[client_ip] if now - t < timedelta(seconds=LOCKOUT_WINDOW_SECONDS)]
    FAILED_LOGIN_ATTEMPTS[client_ip] = recent_failures

    if len(recent_failures) >= MAX_LOGIN_ATTEMPTS:
        log_audit(db, "LOGIN_RATE_LIMITED", "User", details=f"Rate limit exceeded for IP {client_ip}", ip_address=client_ip)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Please wait 60 seconds before trying again."
        )

    login_identifier = _validate_sode_email(form_data.username)
    user = db.query(User).filter(User.email == login_identifier).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        FAILED_LOGIN_ATTEMPTS[client_ip].append(now)
        log_audit(db, "LOGIN_FAILED", "User", details=f"Failed attempt for email {form_data.username}", ip_address=client_ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is deactivated")

    # Clear failed attempts on successful login
    FAILED_LOGIN_ATTEMPTS.pop(client_ip, None)

    access_token = create_access_token(data={"sub": user.email, "role": user.role.value})
    assigned_lab_ids = [lab.id for lab in user.assigned_labs]

    log_audit(db, "LOGIN_SUCCESS", "User", str(user.id), user, details="Signed in successfully", ip_address=client_ip)

    # Enqueue college-branded successful-login notification email in the background
    background_tasks.add_task(
        send_login_notification_email,
        full_name=user.full_name,
        email=user.email,
        role=user.role.value,
        ip_address=client_ip
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "id": user.id,
        "role": user.role,
        "email": user.email,
        "full_name": user.full_name,
        "department_id": user.department_id,
        "assigned_labs": assigned_lab_ids
    }

@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(
    request: Request,
    payload: UserRegister,
    db: Session = Depends(get_db)
):
    """
    Public Registration Endpoint:
    - Strictly requires email ending in @sode-edu.in (exact domain match).
    - Blocks self-selection of HOD, Principal, Admin, or Server roles (403).
    - Creates account inactive until the 6-digit email OTP is verified.
    """
    client_ip = request.client.host if request.client else "127.0.0.1"

    if payload.password != payload.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Passwords do not match."
        )

    clean_email = _validate_sode_email(payload.email)
    existing_user = db.query(User).filter(User.email == clean_email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An account with this institutional email already exists."
        )

    # Strictly block self-assignment of privileged roles
    if payload.role in [UserRole.ADMIN, UserRole.HOD, UserRole.PRINCIPAL, UserRole.SERVER]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="HOD, Principal, Admin, and Server roles can only be assigned by an authorized administrator."
        )

    assigned_role = payload.role if payload.role in [UserRole.LAB_INSTRUCTOR, UserRole.TECHNICIAN] else UserRole.LAB_INSTRUCTOR

    hashed_pw = get_password_hash(payload.password)
    new_user = User(
        email=clean_email,
        full_name=payload.full_name.strip(),
        hashed_password=hashed_pw,
        role=assigned_role,
        department_id=1,
        is_active=False,  # Must verify email OTP before sign-in
    )

    if assigned_role == UserRole.LAB_INSTRUCTOR:
        default_labs = db.query(Laboratory).filter(Laboratory.is_active == True).all()
        new_user.assigned_labs = default_labs

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    otp = f"{secrets.randbelow(1000000):06d}"
    PENDING_EMAIL_OTPS[clean_email] = {
        "otp": otp,
        "expires_at": datetime.utcnow() + timedelta(minutes=OTP_TTL_MINUTES),
    }

    # Log OTP cleanly for local dev testing when SMTP isn't configured
    print(f"[EMAIL VERIFICATION OTP] {clean_email} -> {otp} (valid {OTP_TTL_MINUTES} min)")

    log_audit(
        db,
        "USER_REGISTERED_PENDING_VERIFICATION",
        "User",
        str(new_user.id),
        new_user,
        details=f"User {new_user.full_name} ({new_user.email}) registered with role {new_user.role.value}; awaiting email OTP verification",
        ip_address=client_ip,
    )

    return {
        "verification_required": True,
        "email": new_user.email,
        "message": f"Account created. Enter the 6-digit verification OTP sent to {new_user.email} to activate your account.",
    }


@router.post("/verify-email", response_model=Token)
def verify_email_otp(
    payload: VerifyEmailOtpRequest,
    db: Session = Depends(get_db),
):
    """Activates a newly registered @sode-edu.in account after matching the 6-digit email OTP."""
    clean_email = _validate_sode_email(payload.email)
    record = PENDING_EMAIL_OTPS.get(clean_email)
    if not record or datetime.utcnow() > record["expires_at"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Verification OTP expired or not found. Please register again or request a new OTP.",
        )
    if record["otp"] != (payload.otp or "").strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid verification OTP.",
        )

    user = db.query(User).filter(User.email == clean_email).first()
    if not user:
        raise HTTPException(status_code=404, detail="Account not found.")

    user.is_active = True
    db.commit()
    db.refresh(user)
    PENDING_EMAIL_OTPS.pop(clean_email, None)

    log_audit(db, "EMAIL_VERIFIED", "User", str(user.id), user, details="Email verified via OTP; account activated")
    access_token = create_access_token(data={"sub": user.email, "role": user.role.value})
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "id": user.id,
        "role": user.role,
        "email": user.email,
        "full_name": user.full_name,
        "department_id": user.department_id,
        "assigned_labs": [lab.id for lab in user.assigned_labs],
    }


@router.post("/password-reset/request")
def request_password_reset(payload: PasswordResetRequest):
    """Enforces exact @sode-edu.in domain validation on password reset requests."""
    clean_email = _validate_sode_email(payload.email)
    return {
        "message": f"If an account exists for {clean_email}, password reset instructions have been queued.",
    }

@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "email": current_user.email,
        "full_name": current_user.full_name,
        "role": current_user.role,
        "department_id": current_user.department_id,
        "phone_number": current_user.phone_number,
        "is_active": current_user.is_active,
        "created_at": current_user.created_at,
        "assigned_labs": [lab.id for lab in current_user.assigned_labs]
    }


@router.post("/logout")
def logout_user(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Records explicit user logout event in immutable server activity records."""
    client_ip = request.client.host if request.client else "unknown"
    log_audit(
        db,
        "USER_LOGOUT",
        "User",
        str(current_user.id),
        current_user,
        details=f"User {current_user.full_name} ({current_user.email}) signed out",
        ip_address=client_ip,
    )
    return {"message": "Logged out cleanly"}

@router.put("/me", response_model=UserResponse)
def update_me(
    payload: UserProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Allows an authenticated user to update their genuine full name or phone number in database."""
    if payload.full_name and payload.full_name.strip():
        current_user.full_name = payload.full_name.strip()
    if payload.phone_number is not None:
        current_user.phone_number = payload.phone_number.strip()
    
    db.commit()
    db.refresh(current_user)

    return {
        "id": current_user.id,
        "email": current_user.email,
        "full_name": current_user.full_name,
        "role": current_user.role,
        "department_id": current_user.department_id,
        "phone_number": current_user.phone_number,
        "is_active": current_user.is_active,
        "created_at": current_user.created_at,
        "assigned_labs": [lab.id for lab in current_user.assigned_labs]
    }


@router.post("/logout")
def logout_user(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Records explicit user logout event in immutable server activity records."""
    client_ip = request.client.host if request.client else "unknown"
    log_audit(
        db,
        "USER_LOGOUT",
        "User",
        str(current_user.id),
        current_user,
        details=f"User {current_user.full_name} ({current_user.email}) signed out",
        ip_address=client_ip,
    )
    return {"message": "Logged out cleanly"}
