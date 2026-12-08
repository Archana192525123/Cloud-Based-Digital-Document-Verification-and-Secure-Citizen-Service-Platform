import os
import base64
from pathlib import Path
from urllib.parse import quote_plus
from dotenv import load_dotenv

# Load .env strictly from project root or backend directory (never walk up parent OS directories)
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
_BACKEND_DIR = Path(__file__).resolve().parent.parent
for _candidate_env in (_PROJECT_ROOT / '.env', _BACKEND_DIR / '.env'):
    if _candidate_env.exists():
        load_dotenv(dotenv_path=_candidate_env)
        break

BASE_DIR = Path(__file__).resolve().parent.parent

_PLACEHOLDER_MARKERS = (
    '[project-ref]',
    '[your-db-password]',
    '[your-password]',
    '[region]',
    'your-project-ref',
    'your-supabase',
    '<project-ref>',
    '<your-password>',
    '<your-db-password>',
)


def is_placeholder_value(value: str) -> bool:
    """Returns True if a config value is blank or contains template placeholders."""
    if not value or not value.strip():
        return True
    lowered = value.strip().lower()
    return any(marker in lowered for marker in _PLACEHOLDER_MARKERS)


def normalize_database_url(url: str) -> str:
    """
    Normalizes database connection URLs for SQLAlchemy 2.0 compatibility.
    Converts legacy 'postgres://' scheme (sometimes provided by cloud tools)
    to 'postgresql://'. Returns '' for blank or placeholder values.
    """
    if is_placeholder_value(url):
        return ''
    cleaned = url.strip()
    if cleaned.startswith('postgres://'):
        cleaned = 'postgresql://' + cleaned[len('postgres://'):]
    return cleaned


def build_supabase_database_url() -> str:
    """
    Resolves the primary DATABASE_URL from env or individual SUPABASE_DB_* vars.
    Returns empty string if unconfigured so database.py falls back to SQLite.
    """
    direct_url = normalize_database_url(os.getenv('DATABASE_URL', ''))
    if direct_url:
        return direct_url

    host = os.getenv('SUPABASE_DB_HOST', '').strip()
    port = os.getenv('SUPABASE_DB_PORT', '6543').strip() or '6543'
    user = os.getenv('SUPABASE_DB_USER', '').strip()
    password = os.getenv('SUPABASE_DB_PASSWORD', '')
    dbname = os.getenv('SUPABASE_DB_NAME', 'postgres').strip() or 'postgres'
    sslmode = os.getenv('SUPABASE_DB_SSLMODE', 'require').strip() or 'require'

    if (
        not is_placeholder_value(host)
        and not is_placeholder_value(user)
        and not is_placeholder_value(password)
    ):
        encoded_user = quote_plus(user)
        encoded_password = quote_plus(password)
        return (
            f"postgresql://{encoded_user}:{encoded_password}@"
            f"{host}:{port}/{dbname}?sslmode={sslmode}"
        )

    return ''


class Config:
    SECRET_KEY = os.getenv('SECRET_KEY', 'securedoc-super-secret-jwt-key-2026-production-ready')
    JWT_EXPIRATION_HOURS = int(os.getenv('JWT_EXPIRATION_HOURS', '24'))

    # 256-bit AES Key (32 bytes). If not provided, derive deterministic fallback
    _enc_key = os.getenv('ENCRYPTION_KEY')
    if _enc_key:
        try:
            ENCRYPTION_KEY = base64.b64decode(_enc_key)
        except Exception:
            ENCRYPTION_KEY = _enc_key.encode('utf-8')[:32].ljust(32, b'#')
    else:
        # Default 32-byte key for local demo
        ENCRYPTION_KEY = b'SecureDocPlatformAES256GCMSecret'

    # Database configuration: Supabase PostgreSQL primary, with automatic SQLite fallback
    SUPABASE_DB_HOST = os.getenv('SUPABASE_DB_HOST', '').strip()
    SUPABASE_DB_PORT = os.getenv('SUPABASE_DB_PORT', '6543').strip() or '6543'
    SUPABASE_DB_USER = os.getenv('SUPABASE_DB_USER', '').strip()
    SUPABASE_DB_PASSWORD = os.getenv('SUPABASE_DB_PASSWORD', '')
    SUPABASE_DB_NAME = os.getenv('SUPABASE_DB_NAME', 'postgres').strip() or 'postgres'
    SUPABASE_DB_SSLMODE = os.getenv('SUPABASE_DB_SSLMODE', 'require').strip() or 'require'

    DATABASE_URL = build_supabase_database_url()

    # SQLite fallback path for zero-config demonstration if Supabase is unconfigured/unreachable
    SQLITE_PATH = BASE_DIR / 'securedoc.db'
    SQLITE_URL = f"sqlite:///{SQLITE_PATH}"

    # File uploads & storage
    UPLOAD_FOLDER = BASE_DIR / 'uploads'
    MAX_CONTENT_LENGTH = 15 * 1024 * 1024  # 15 MB limit
    ALLOWED_EXTENSIONS = {'pdf', 'jpg', 'jpeg', 'png'}
    ALLOWED_MIME_TYPES = {
        'application/pdf',
        'image/jpeg',
        'image/png',
        'image/pjpeg',
        'application/x-pdf'
    }

    # Cloud storage adapter config: 'supabase', 'local', or 's3'
    STORAGE_BACKEND = os.getenv('STORAGE_BACKEND', 'supabase').strip().lower()
    SUPABASE_URL = os.getenv('SUPABASE_URL', '').strip().rstrip('/')
    SUPABASE_SERVICE_ROLE_KEY = os.getenv('SUPABASE_SERVICE_ROLE_KEY', '').strip()
    SUPABASE_SECRET_KEY = os.getenv('SUPABASE_SECRET_KEY', '').strip()
    SUPABASE_STORAGE_KEY = next(
        (k for k in (SUPABASE_SERVICE_ROLE_KEY, SUPABASE_SECRET_KEY) if not is_placeholder_value(k)),
        '',
    )
    SUPABASE_STORAGE_BUCKET = os.getenv('SUPABASE_STORAGE_BUCKET', 'securedoc-citizen-vault').strip() or 'securedoc-citizen-vault'

    # Optional AWS S3 config (if STORAGE_BACKEND=s3)
    AWS_ACCESS_KEY_ID = os.getenv('AWS_ACCESS_KEY_ID', '')
    AWS_SECRET_ACCESS_KEY = os.getenv('AWS_SECRET_ACCESS_KEY', '')
    AWS_REGION = os.getenv('AWS_REGION', 'us-east-1')
    AWS_S3_BUCKET_NAME = os.getenv('AWS_S3_BUCKET_NAME', 'securedoc-citizen-vault')

    # Security & CORS (comma-separated origins for Vercel/custom domains, or '*')
    BCRYPT_ROUNDS = 12
    CORS_ORIGINS = [
        origin.strip().rstrip('/')
        for origin in os.getenv('CORS_ORIGINS', '*').split(',')
        if origin.strip()
    ] or ['*']

    @classmethod
    def is_supabase_storage_configured(cls, url: str = None, key: str = None) -> bool:
        target_url = (url if url is not None else cls.SUPABASE_URL).strip().rstrip('/')
        if key is not None:
            target_key = key.strip()
        else:
            target_key = next(
                (
                    k.strip()
                    for k in (cls.SUPABASE_STORAGE_KEY, cls.SUPABASE_SERVICE_ROLE_KEY, cls.SUPABASE_SECRET_KEY)
                    if not is_placeholder_value(k)
                ),
                '',
            )
        if is_placeholder_value(target_url) or is_placeholder_value(target_key):
            return False
        return target_url.startswith(('https://', 'http://'))
