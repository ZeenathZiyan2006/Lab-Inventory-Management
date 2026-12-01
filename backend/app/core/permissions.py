from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from typing import List, Optional
from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.models import User, UserRole, Laboratory

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")
oauth2_scheme_optional = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)

def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    payload = decode_access_token(token)
    if payload is None:
        raise credentials_exception
    email: str = payload.get("sub")
    if email is None:
        raise credentials_exception
    user = db.query(User).filter(User.email == email).first()
    if user is None:
        raise credentials_exception
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is deactivated")
    return user

def get_optional_current_user(
    token: Optional[str] = Depends(oauth2_scheme_optional),
    db: Session = Depends(get_db)
) -> Optional[User]:
    if not token:
        return None
    try:
        payload = decode_access_token(token)
        if payload is None:
            return None
        email: str = payload.get("sub")
        if email is None:
            return None
        user = db.query(User).filter(User.email == email).first()
        if user is None or not user.is_active:
            return None
        return user
    except Exception:
        return None

ADMIN_ROLES = {UserRole.ADMIN, UserRole.SERVER}

def is_admin_or_server(user: Optional[User]) -> bool:
    """Returns True if the user is an institutional Administrator or master Server controller."""
    return user is not None and user.role in ADMIN_ROLES

def require_roles(allowed_roles: List[UserRole]):
    def role_checker(current_user: User = Depends(get_current_user)) -> User:
        # Server user is the master laboratory controller handling purchases, repairs, transfers, and inventory
        if current_user.role == UserRole.SERVER or current_user.role in allowed_roles:
            return current_user
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Operation not permitted. Required role: {[r.value for r in allowed_roles]}"
        )
    return role_checker

def verify_lab_access(user: Optional[User], lab_id: int, db: Session) -> bool:
    """Verifies if the user has permission to manage or view the given laboratory."""
    if user is None:
        return False
    if user.role in [UserRole.ADMIN, UserRole.SERVER, UserRole.HOD, UserRole.PRINCIPAL, UserRole.TECHNICIAN]:
        return True
    
    # For Lab Instructor, check explicitly assigned laboratories
    assigned_lab_ids = [lab.id for lab in user.assigned_labs]
    if lab_id in assigned_lab_ids:
        return True
    
    return False
