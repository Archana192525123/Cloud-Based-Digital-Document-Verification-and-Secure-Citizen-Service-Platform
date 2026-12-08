from flask import Blueprint, g
from sqlalchemy import func
from app.models.document import Document
from app.models.user import User
from app.models.access_request import AccessRequest
from app.models.notification import Notification
from app.middleware.auth_middleware import token_required, admin_required
from app.utils.helpers import api_response

dashboard_bp = Blueprint('dashboard', __name__, url_prefix='/api/dashboard')

@dashboard_bp.route('/citizen', methods=['GET'])
@token_required
def citizen_dashboard():
    """
    Module 3: Citizen Service Dashboard metrics.
    All statistics are strictly computed dynamically from the database.
    """
    uid = g.current_user.id
    db = g.db

    total_uploaded = db.query(Document).filter_by(user_id=uid).count()
    verified_count = db.query(Document).filter_by(user_id=uid, verification_status='VERIFIED').count()
    pending_count = db.query(Document).filter_by(user_id=uid, verification_status='PENDING').count()
    rejected_count = db.query(Document).filter_by(user_id=uid, verification_status='REJECTED').count()
    access_requests_count = db.query(AccessRequest).filter_by(user_id=uid).count()

    unread_notifs = db.query(Notification).filter_by(user_id=uid, is_read=False).count()

    recent_documents = db.query(Document).filter_by(user_id=uid).order_by(Document.upload_timestamp.desc()).limit(8).all()
    recent_requests = db.query(AccessRequest).filter_by(user_id=uid).order_by(AccessRequest.request_date.desc()).limit(5).all()

    return api_response(True, "Citizen dashboard data retrieved.", {
        "metrics": {
            "total_uploaded": total_uploaded,
            "verified_documents": verified_count,
            "pending_documents": pending_count,
            "rejected_documents": rejected_count,
            "access_requests": access_requests_count,
            "unread_notifications": unread_notifs
        },
        "recent_documents": [doc.to_dict() for doc in recent_documents],
        "recent_requests": [req.to_dict() for req in recent_requests]
    })

@dashboard_bp.route('/admin', methods=['GET'])
@admin_required
def admin_dashboard():
    """
    Module 3: Administrator Service Dashboard metrics.
    Dynamic metrics, pending queues, and visual analytics data.
    """
    db = g.db

    total_citizens = db.query(User).filter_by(role='citizen').count()
    total_documents = db.query(Document).count()
    verified_documents = db.query(Document).filter_by(verification_status='VERIFIED').count()
    pending_documents = db.query(Document).filter_by(verification_status='PENDING').count()
    rejected_documents = db.query(Document).filter_by(verification_status='REJECTED').count()
    total_access_requests = db.query(AccessRequest).count()
    pending_access_requests = db.query(AccessRequest).filter_by(status='Pending').count()

    # Average verification duration across all verified/rejected items
    avg_duration = db.query(func.avg(Document.verification_duration_seconds)).filter(
        Document.verification_status.in_(['VERIFIED', 'REJECTED'])
    ).scalar() or 0

    recent_submissions = db.query(Document).order_by(Document.upload_timestamp.desc()).limit(8).all()
    pending_queue = db.query(Document).filter_by(verification_status='PENDING').order_by(Document.upload_timestamp.asc()).limit(8).all()

    # Category breakdown for charts
    categories = db.query(
        Document.document_type,
        func.count(Document.id)
    ).group_by(Document.document_type).all()

    return api_response(True, "Admin dashboard data retrieved.", {
        "metrics": {
            "total_citizens": total_citizens,
            "total_documents": total_documents,
            "verified_documents": verified_documents,
            "pending_documents": pending_documents,
            "rejected_documents": rejected_documents,
            "total_access_requests": total_access_requests,
            "pending_access_requests": pending_access_requests,
            "avg_verification_seconds": round(float(avg_duration or 0), 1)
        },
        "recent_submissions": [doc.to_dict() for doc in recent_submissions],
        "pending_queue": [doc.to_dict() for doc in pending_queue],
        "category_distribution": {cat: cnt for cat, cnt in categories}
    })
