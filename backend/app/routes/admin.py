from datetime import datetime, timezone
from flask import Blueprint, request, g
from sqlalchemy import func
from app.models.document import Document
from app.models.user import User
from app.models.audit_log import AuditLog
from app.middleware.auth_middleware import admin_required
from app.services.audit_service import AuditService
from app.services.notification_service import NotificationService
from app.utils.helpers import api_response

admin_bp = Blueprint('admin', __name__, url_prefix='/api/admin')

@admin_bp.route('/documents/pending', methods=['GET'])
@admin_required
def list_pending_documents():
    """Returns all documents awaiting administrator verification."""
    docs = g.db.query(Document).filter_by(verification_status='PENDING').order_by(Document.upload_timestamp.asc()).all()
    return api_response(True, "Pending documents retrieved.", {
        "documents": [doc.to_dict() for doc in docs],
        "count": len(docs)
    })

@admin_bp.route('/documents/<doc_id>/start-review', methods=['PUT'])
@admin_required
def start_document_review(doc_id):
    """Marks when administrator began actively reviewing the document."""
    doc = g.db.query(Document).filter_by(id=doc_id).first()
    if not doc:
        return api_response(False, "Document not found.", status_code=404)
    
    if not doc.verification_start_time:
        doc.verification_start_time = datetime.now(timezone.utc)
        g.db.commit()
    
    return api_response(True, "Verification review clock started.", {
        "document": doc.to_dict()
    })

@admin_bp.route('/documents/<doc_id>/verify', methods=['PUT'])
@admin_required
def verify_document(doc_id):
    """
    Module 2: Administrator verifies a document.
    Calculates verification duration and notifies citizen.
    """
    doc = g.db.query(Document).filter_by(id=doc_id).first()
    if not doc:
        return api_response(False, "Document not found.", status_code=404)

    now = datetime.now(timezone.utc)
    doc.verification_status = 'VERIFIED'
    doc.rejection_reason = None
    if not doc.verification_start_time:
        doc.verification_start_time = doc.upload_timestamp
    doc.verification_completion_time = now
    
    # Calculate total duration in seconds from upload to completion
    # Handle both naive and tz-aware upload_timestamp
    up_time = doc.upload_timestamp
    if up_time.tzinfo is None:
        up_time = up_time.replace(tzinfo=timezone.utc)
    duration = int((now - up_time).total_seconds())
    doc.verification_duration_seconds = max(duration, 1)
    doc.verified_by = g.current_user.id
    
    g.db.commit()

    AuditService.log(
        g.db,
        "DOCUMENT_VERIFIED",
        "DOCUMENT",
        user_id=g.current_user.id,
        resource_id=doc.id,
        details=f"Admin {g.current_user.name} approved '{doc.document_name}' for citizen {doc.owner.name} in {doc.format_duration()}."
    )

    NotificationService.notify(
        g.db,
        doc.user_id,
        "Document Verified Successfully",
        f"Your document '{doc.document_name}' has been reviewed and successfully verified by our administrator. Verification duration: {doc.format_duration()}.",
        notif_type="success",
        related_document_id=doc.id
    )

    return api_response(True, "Document verified successfully.", {
        "document": doc.to_dict()
    })

@admin_bp.route('/documents/<doc_id>/reject', methods=['PUT'])
@admin_required
def reject_document(doc_id):
    """
    Module 2: Administrator rejects a document with a mandatory reason.
    """
    data = request.get_json() or {}
    reason = (data.get('reason') or '').strip()

    if not reason:
        return api_response(False, "A specific rejection reason must be provided.", status_code=400)

    doc = g.db.query(Document).filter_by(id=doc_id).first()
    if not doc:
        return api_response(False, "Document not found.", status_code=404)

    now = datetime.now(timezone.utc)
    doc.verification_status = 'REJECTED'
    doc.rejection_reason = reason
    if not doc.verification_start_time:
        doc.verification_start_time = doc.upload_timestamp
    doc.verification_completion_time = now
    
    up_time = doc.upload_timestamp
    if up_time.tzinfo is None:
        up_time = up_time.replace(tzinfo=timezone.utc)
    duration = int((now - up_time).total_seconds())
    doc.verification_duration_seconds = max(duration, 1)
    doc.verified_by = g.current_user.id


    g.db.commit()

    AuditService.log(
        g.db,
        "DOCUMENT_REJECTED",
        "DOCUMENT",
        user_id=g.current_user.id,
        resource_id=doc.id,
        details=f"Rejected '{doc.document_name}'. Reason: {reason}"
    )

    NotificationService.notify(
        g.db,
        doc.user_id,
        "Document Verification Unsuccessful",
        f"Your document '{doc.document_name}' was rejected by the administrator. Reason: {reason}. You may re-upload a compliant copy.",
        notif_type="danger",
        related_document_id=doc.id
    )

    return api_response(True, "Document marked as rejected.", {
        "document": doc.to_dict()
    })

@admin_bp.route('/users', methods=['GET'])
@admin_required
def list_citizens():
    """Lists all registered citizens and their associated document count."""
    users = g.db.query(User).filter_by(role='citizen').order_by(User.created_at.desc()).all()
    user_list = []
    for u in users:
        u_dict = u.to_dict()
        u_dict["total_documents"] = len(u.documents)
        u_dict["verified_documents"] = sum(1 for d in u.documents if d.verification_status == 'VERIFIED')
        user_list.append(u_dict)

    return api_response(True, "Citizen users retrieved.", {
        "users": user_list,
        "count": len(user_list)
    })

@admin_bp.route('/users/<user_id>/toggle-status', methods=['PUT'])
@admin_required
def toggle_user_status(user_id):
    """Admin can activate or deactivate citizen account."""
    if user_id == g.current_user.id:
        return api_response(False, "Cannot modify your own administrator account status.", status_code=400)

    user = g.db.query(User).filter_by(id=user_id).first()
    if not user:
        return api_response(False, "User not found.", status_code=404)

    user.is_active = not user.is_active
    g.db.commit()

    status_str = "activated" if user.is_active else "deactivated"
    AuditService.log(
        g.db,
        "USER_STATUS_TOGGLED",
        "USER",
        user_id=g.current_user.id,
        resource_id=user.id,
        details=f"User {user.email} was {status_str} by admin."
    )

    return api_response(True, f"User account has been {status_str}.", {
        "user": user.to_dict()
    })

@admin_bp.route('/audit-logs', methods=['GET'])
@admin_required
def list_audit_logs():
    """Returns recent system audit logs."""
    limit = min(int(request.args.get('limit', 50)), 100)
    logs = g.db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).all()
    return api_response(True, "Audit logs retrieved.", {
        "logs": [log.to_dict() for log in logs],
        "count": len(logs)
    })

@admin_bp.route('/analytics', methods=['GET'])
@admin_required
def get_verification_analytics():
    """
    Returns dynamic database statistics for analytics and charts:
    - Status breakdown
    - Category distribution
    - Average verification time in seconds
    """
    # Status count
    status_counts = g.db.query(
        Document.verification_status,
        func.count(Document.id)
    ).group_by(Document.verification_status).all()
    status_dict = {'PENDING': 0, 'VERIFIED': 0, 'REJECTED': 0}
    for status, count in status_counts:
        status_dict[status] = count

    # Category count
    category_counts = g.db.query(
        Document.document_type,
        func.count(Document.id)
    ).group_by(Document.document_type).all()
    categories_dict = {cat: cnt for cat, cnt in category_counts}

    # Avg verification duration
    avg_duration = g.db.query(
        func.avg(Document.verification_duration_seconds)
    ).filter(Document.verification_status.in_(['VERIFIED', 'REJECTED'])).scalar()

    return api_response(True, "Analytics retrieved.", {
        "status_distribution": status_dict,
        "category_distribution": categories_dict,
        "average_verification_seconds": round(float(avg_duration or 0), 1)
    })
