import os
from pathlib import Path
from urllib.parse import urlparse
from flask import Flask, send_from_directory, request, make_response
from app.config import Config
from app.database import init_db, get_db_backend
from app.services.storage_service import storage_service
from app.routes import (
    auth_bp,
    documents_bp,
    admin_bp,
    access_requests_bp,
    dashboard_bp,
    notifications_bp
)
from app.utils.helpers import api_response

def _is_origin_allowed(origin: str, pattern: str) -> bool:
    if origin == pattern:
        return True
    if '://*.' in pattern:
        pat_scheme, pat_domain = pattern.split('://*.', 1)
        parsed = urlparse(origin)
        if parsed.scheme != pat_scheme or not parsed.netloc:
            return False
        host = parsed.netloc.lower()
        suffix = '.' + pat_domain.lower()
        return host.endswith(suffix) and len(host) > len(suffix)
    return False


def _resolve_cors_origin(origin: str | None, allowed_origins: list[str]) -> str | None:
    if not allowed_origins:
        return None
    if '*' in allowed_origins:
        return origin or '*'
    if not origin:
        return None
    normalized_origin = origin.rstrip('/')
    for pattern in allowed_origins:
        if _is_origin_allowed(normalized_origin, pattern):
            return origin
    return None


def create_app():
    # Frontend directory: frontend/public or build
    frontend_dir = Path(__file__).resolve().parent.parent.parent / 'frontend' / 'public'
    if not frontend_dir.exists():
        frontend_dir.mkdir(parents=True, exist_ok=True)

    app = Flask(
        __name__,
        static_folder=str(frontend_dir),
        static_url_path=''
    )
    app.config.from_object(Config)

    # Initialize Database tables
    init_db()

    def apply_cors_headers(response):
        allowed = app.config.get('CORS_ORIGINS', Config.CORS_ORIGINS)
        cors_origin = _resolve_cors_origin(request.headers.get('Origin'), allowed)
        if cors_origin:
            response.headers['Access-Control-Allow-Origin'] = cors_origin
            if cors_origin != '*':
                response.headers['Access-Control-Allow-Credentials'] = 'true'
                response.headers.add('Vary', 'Origin')
            response.headers['Access-Control-Allow-Headers'] = 'Content-Type,Authorization,X-Requested-With'
            response.headers['Access-Control-Allow-Methods'] = 'GET,POST,PUT,DELETE,OPTIONS'
            response.headers['Access-Control-Expose-Headers'] = 'Content-Disposition'
        return response

    # CORS configuration middleware
    @app.after_request
    def add_cors_headers(response):
        return apply_cors_headers(response)

    # Global OPTIONS handler for CORS preflight
    @app.route('/', defaults={'path': ''}, methods=['OPTIONS'])
    @app.route('/<path:path>', methods=['OPTIONS'])
    def handle_options(path):
        return apply_cors_headers(make_response('', 204))

    # Register API Blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(documents_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(access_requests_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(notifications_bp)

    # API health check endpoint
    @app.route('/api/health', methods=['GET'])
    def health_check():
        return api_response(True, "SecureDoc API Service is online.", {
            "version": "1.0.0",
            "environment": os.getenv("FLASK_ENV", "development"),
            "encryption": "AES-256-GCM Authenticated",
            "database_backend": get_db_backend(),
            "storage_backend": storage_service.active_backend_name,
            "status": "operational"
        })

    # Serve Single Page Application (SPA) frontend
    @app.route('/')
    def serve_index():
        index_file = frontend_dir / 'index.html'
        if index_file.exists():
            return send_from_directory(str(frontend_dir), 'index.html')
        return api_response(True, "SecureDoc Backend API Active. Frontend index.html not yet placed in public/.")

    @app.route('/<path:path>')
    def serve_static_or_spa(path):
        # Don't hijack /api routes
        if path.startswith('api/'):
            return api_response(False, f"Endpoint /{path} not found.", status_code=404)
        target = frontend_dir / path
        if target.exists() and not target.is_dir():
            return send_from_directory(str(frontend_dir), path)
        # Fallback to SPA index.html for client-side routing
        index_file = frontend_dir / 'index.html'
        if index_file.exists():
            return send_from_directory(str(frontend_dir), 'index.html')
        return api_response(False, "Resource not found.", status_code=404)

    # Error Handlers
    @app.errorhandler(413)
    def file_too_large(e):
        return api_response(False, f"Uploaded file exceeds maximum limit of {Config.MAX_CONTENT_LENGTH // (1024 * 1024)} MB.", status_code=413, error="FILE_TOO_LARGE")

    @app.errorhandler(404)
    def not_found(e):
        return api_response(False, "The requested resource was not found.", status_code=404, error="NOT_FOUND")

    @app.errorhandler(500)
    def internal_error(e):
        return api_response(False, "Internal server error occurred.", status_code=500, error="INTERNAL_SERVER_ERROR")

    return app
