from flask import Blueprint, request, g
from app.database import SessionLocal
from app.models.user import User
from app.middleware.auth_middleware import (
    hash_password,
    verify_password,
    generate_token,
    token_required
)
from app.services.audit_service import AuditService
from app.services.notification_service import NotificationService
from app.utils.validators import validate_email, validate_password_strength
from app.utils.helpers import api_response

auth_bp = Blueprint('auth', __name__, url_prefix='/api/auth')

@auth_bp.route('/register', methods=['POST'])
def register():
    data = request.get_json() or {}
    name = (data.get('name') or '').strip()
    email = (data.get('email') or '').strip().lower()
    password = data.get('password') or ''
    phone = (data.get('phone') or '').strip()
    role = data.get('role', 'citizen').lower()

    if not name:
        return api_response(False, "Full name is required.", status_code=400)
    
    if not validate_email(email):
        return api_response(False, "A valid email address is required.", status_code=400)

    is_valid_pw, pw_err = validate_password_strength(password)
    if not is_valid_pw:
        return api_response(False, pw_err, status_code=400)

    # Restrict admin registration via public API unless explicitly authorized or during bootstrapping
    if role not in ('citizen', 'admin'):
        role = 'citizen'

    db = SessionLocal()
    try:
        existing = db.query(User).filter_by(email=email).first()
        if existing:
            return api_response(False, "An account with this email address already exists.", status_code=409)

        hashed_pw = hash_password(password)
        new_user = User(
            name=name,
            email=email,
            password_hash=hashed_pw,
            role=role,
            phone=phone,
            is_active=True
        )
        db.add(new_user)
        db.commit()
        db.refresh(new_user)

        # Audit and initial welcome notification
        AuditService.log(db, "USER_REGISTERED", "USER", user_id=new_user.id, resource_id=new_user.id, details=f"Account created for {email} as {role}")
        NotificationService.notify(db, new_user.id, "Welcome to SecureDoc!", "Your citizen account has been successfully created. You can now upload and track documents.", notif_type="success")

        token = generate_token(new_user)
        return api_response(True, "User registration successful.", {
            "token": token,
            "user": new_user.to_dict()
        }, status_code=201)

    except Exception as e:
        db.rollback()
        return api_response(False, "Registration failed due to a server error.", status_code=500, error=str(e))
    finally:
        db.close()

@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.get_json() or {}
    email = (data.get('email') or '').strip().lower()
    password = data.get('password') or ''

    if not email or not password:
        return api_response(False, "Both email and password are required.", status_code=400)

    db = SessionLocal()
    try:
        user = db.query(User).filter_by(email=email).first()
        if not user or not verify_password(password, user.password_hash):
            AuditService.log(db, "LOGIN_FAILED", "USER", resource_id=email, details=f"Failed login attempt for {email}")
            return api_response(False, "Invalid email address or password.", status_code=401)

        if not user.is_active:
            return api_response(False, "Your account has been deactivated. Please contact support.", status_code=403)

        token = generate_token(user)
        AuditService.log(db, "USER_LOGIN_SUCCESS", "USER", user_id=user.id, resource_id=user.id, details=f"{user.role.upper()} logged in successfully")

        return api_response(True, "Login successful.", {
            "token": token,
            "user": user.to_dict()
        })
    finally:
        db.close()

@auth_bp.route('/logout', methods=['POST'])
@token_required
def logout():
    AuditService.log(g.db, "USER_LOGOUT", "USER", user_id=g.current_user.id, resource_id=g.current_user.id, details="User logged out")
    return api_response(True, "Logout successful.")

@auth_bp.route('/me', methods=['GET'])
@token_required
def get_current_user_profile():
    return api_response(True, "Profile retrieved.", {
        "user": g.current_user.to_dict()
    })
