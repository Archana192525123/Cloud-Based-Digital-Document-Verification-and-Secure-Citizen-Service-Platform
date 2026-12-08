import logging
from flask import request
from app.models.audit_log import AuditLog

logger = logging.getLogger(__name__)

class AuditService:
    @staticmethod
    def log(db, action: str, resource_type: str, user_id: str = None, resource_id: str = None, details: str = None):
        """
        Records an audit entry for security compliance and tracking.
        """
        ip_addr = "127.0.0.1"
        user_agent = "Unknown"
        try:
            if request:
                ip_addr = request.headers.get('X-Forwarded-For', request.remote_addr or '127.0.0.1')
                user_agent = request.headers.get('User-Agent', 'Unknown')[:250]
        except RuntimeError:
            # Outside request context (e.g. background tasks or seeds)
            pass

        try:
            log_entry = AuditLog(
                user_id=user_id,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                details=details,
                ip_address=ip_addr,
                user_agent=user_agent
            )
            db.add(log_entry)
            db.commit()
            logger.info(f"[AUDIT] {action} on {resource_type}:{resource_id} by user {user_id}")
        except Exception as e:
            db.rollback()
            logger.error(f"Failed to write audit log: {e}")
