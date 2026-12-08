import jwt
import bcrypt
from datetime import datetime, timedelta, timezone
from functools import wraps
from flask import request, g
from app.config import Config
from app.database import SessionLocal
from app.models.user import User
from app.utils.helpers import api_response

def hash_password(password: str) -> str:
    """Hashes password with bcrypt and work factor 12."""
    salt = bcrypt.gensalt(Config.BCRYPT_ROUNDS)
    hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
    return hashed.decode('utf-8')

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifies plain password against stored bcrypt hash."""
    try:
        return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))
    except Exception:
        return False

def generate_token(user: User) -> str:
    """Generates standard RFC 7519 JSON Web Token (JWT)."""
    payload = {
        'sub': user.id,
        'email': user.email,
        'role': user.role,
        'name': user.name,
        'iat': datetime.now(timezone.utc),
        'exp': datetime.now(timezone.utc) + timedelta(hours=Config.JWT_EXPIRATION_HOURS)
    }
    return jwt.encode(payload, Config.SECRET_KEY, algorithm='HS256')

def decode_token(token: str) -> dict:
    """Decodes and validates JWT token."""
    return jwt.decode(token, Config.SECRET_KEY, algorithms=['HS256'])

def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get('Authorization')
        if not auth_header:
            return api_response(False, "Authentication token missing.", status_code=401, error="UNAUTHORIZED")
        
        parts = auth_header.split()
        if len(parts) != 2 or parts[0].lower() != 'bearer':
            return api_response(False, "Invalid Authorization header format. Expected 'Bearer <token>'.", status_code=401, error="INVALID_TOKEN_FORMAT")

        token = parts[1]
        try:
            payload = decode_token(token)
            db = SessionLocal()
            user = db.query(User).filter_by(id=payload['sub']).first()
            if not user or not user.is_active:
                db.close()
                return api_response(False, "User account is invalid or deactivated.", status_code=401, error="USER_INACTIVE")
            
            # Attach user and db session to Flask application context `g`
            g.current_user = user
            g.db = db
        except jwt.ExpiredSignatureError:
            return api_response(False, "Session token has expired. Please log in again.", status_code=401, error="TOKEN_EXPIRED")
        except jwt.InvalidTokenError:
            return api_response(False, "Invalid authentication token.", status_code=401, error="INVALID_TOKEN")

        try:
            return f(*args, **kwargs)
        finally:
            if hasattr(g, 'db') and g.db:
                g.db.close()

    return decorated

def admin_required(f):
    @wraps(f)
    @token_required
    def decorated(*args, **kwargs):
        if g.current_user.role != 'admin':
            return api_response(False, "Access denied. Administrator privileges required.", status_code=403, error="FORBIDDEN")
        return f(*args, **kwargs)
    return decorated
