import importlib.util
import logging
from urllib.parse import parse_qs, urlparse
from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker, scoped_session
from app.config import Config, normalize_database_url

logger = logging.getLogger(__name__)

Base = declarative_base()
engine = None
_session_factory = None
_active_db_backend = 'sqlite'


def resolve_sqlalchemy_url(raw_url: str) -> tuple[str, dict, str]:
    """
    Resolves a database URL into (sqlalchemy_url, engine_kwargs, backend_label).
    Handles Supabase 'postgres://' URIs, SSL enforcement for Supabase hosts,
    psycopg2 vs psycopg3 driver detection, and pool settings.
    """
    url = normalize_database_url(raw_url)
    if not url:
        return '', {}, 'sqlite'

    parsed = urlparse(url)
    scheme = parsed.scheme.lower()
    host = (parsed.hostname or '').lower()
    query_params = parse_qs(parsed.query)

    if scheme.startswith('postgresql'):
        # Auto-select psycopg3 if psycopg2 is unavailable
        if scheme == 'postgresql' and not importlib.util.find_spec('psycopg2'):
            if importlib.util.find_spec('psycopg'):
                url = 'postgresql+psycopg://' + url[len('postgresql://'):]
                scheme = 'postgresql+psycopg'

        connect_args = {'connect_timeout': 5}
        is_supabase_host = 'supabase.co' in host or 'supabase.com' in host
        if is_supabase_host and 'sslmode' not in query_params:
            connect_args['sslmode'] = Config.SUPABASE_DB_SSLMODE or 'require'

        if scheme == 'postgresql+psycopg' and ('pooler.' in host or parsed.port == 6543):
            connect_args['prepare_threshold'] = None

        engine_kwargs = {
            'pool_pre_ping': True,
            'pool_recycle': 1800,
            'connect_args': connect_args,
        }
        label = 'supabase_postgresql' if is_supabase_host else 'postgresql'
        return url, engine_kwargs, label

    if scheme.startswith('mysql'):
        engine_kwargs = {
            'pool_pre_ping': True,
            'pool_recycle': 3600,
            'connect_args': {'connect_timeout': 3},
        }
        return url, engine_kwargs, 'mysql'

    if scheme.startswith('sqlite'):
        engine_kwargs = {
            'connect_args': {'check_same_thread': False},
        }
        return url, engine_kwargs, 'sqlite'

    return url, {'pool_pre_ping': True}, scheme.split('+')[0]


def get_db_backend() -> str:
    """Returns the currently active database backend identifier."""
    return _active_db_backend


def init_engine():
    global engine, _session_factory, _active_db_backend
    if engine is not None:
        return engine

    resolved_url, engine_kwargs, backend_label = resolve_sqlalchemy_url(Config.DATABASE_URL)

    if resolved_url:
        try:
            candidate_engine = create_engine(resolved_url, **engine_kwargs)
            with candidate_engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            engine = candidate_engine
            _active_db_backend = backend_label
            logger.info(f"Connected successfully to {backend_label} database.")
            print(f"[DATABASE] Connected successfully to {backend_label}.")
        except Exception as e:
            logger.warning(f"Primary database connection ({backend_label}) failed ({e}). Falling back to SQLite local database.")
            print(f"[DATABASE] Primary database ({backend_label}) not reachable ({e}). Gracefully using local SQLite fallback at {Config.SQLITE_PATH}.")
            engine = create_engine(
                Config.SQLITE_URL,
                connect_args={"check_same_thread": False}
            )
            _active_db_backend = 'sqlite'
    else:
        logger.info(f"DATABASE_URL not configured. Using local SQLite fallback at {Config.SQLITE_PATH}.")
        print(f"[DATABASE] Supabase DATABASE_URL not configured. Using local SQLite fallback at {Config.SQLITE_PATH}.")
        engine = create_engine(
            Config.SQLITE_URL,
            connect_args={"check_same_thread": False}
        )
        _active_db_backend = 'sqlite'

    _session_factory = scoped_session(sessionmaker(autocommit=False, autoflush=False, bind=engine))
    return engine


def SessionLocal():
    global _session_factory
    if _session_factory is None:
        init_engine()
    return _session_factory()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    if engine is None:
        init_engine()
    # Import all models so metadata knows them
    import app.models.user
    import app.models.document
    import app.models.access_request
    import app.models.notification
    import app.models.audit_log

    Base.metadata.create_all(bind=engine)
    logger.info("Database tables initialized successfully.")
