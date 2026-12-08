from app.routes.auth import auth_bp
from app.routes.documents import documents_bp
from app.routes.admin import admin_bp
from app.routes.access_requests import access_requests_bp
from app.routes.dashboard import dashboard_bp
from app.routes.notifications import notifications_bp

__all__ = [
    'auth_bp',
    'documents_bp',
    'admin_bp',
    'access_requests_bp',
    'dashboard_bp',
    'notifications_bp'
]
