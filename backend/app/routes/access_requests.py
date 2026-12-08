from datetime import datetime, timezone
from flask import Blueprint, request, g
from app.models.access_request import AccessRequest
from app.models.document import Document
from app.middleware.auth_middleware import token_required, admin_required
from app.services.audit_service import AuditService
from app.services.notification_service import NotificationService
from app.utils.helpers import api_response

access_requests_bp = Blueprint('access_requests', __name__, url_prefix='/api/access-requests')

@access_requests_bp.route('', methods=['POST'])
@token_required
def create_access_request():
    """
    IAM System: Citizen requests access to a document or controlled sharing.
    """
    data = request.get_json() or {}
    document_id = (data.get('document_id') or '').strip()
    reason = (data.get('reason') or '').strip()

    if not document_id:
        return api_response(False, "Document ID is required.", status_code=400)

    if not reason or len(reason) < 5:
        return api_response(False, "Please provide a valid justification/reason (at least 5 characters).", status_code=400)

    doc = g.db.query(Document).filter_by(id=document_id).first()
    if not doc:
        return api_response(False, "Referenced document does not exist.", status_code=404)

    # Check if there is an existing pending request
    existing = g.db.query(AccessRequest).filter_by(
        user_id=g.current_user.id,
        document_id=document_id,
        status='Pending'
    ).first()
    if existing:
        return api_response(False, "You already have a pending access request for this document.", status_code=409)

    new_request = AccessRequest(
        user_id=g.current_user.id,
        document_id=document_id,
        reason=reason,
        status='Pending',
        request_date=datetime.now(timezone.utc)
    )
    g.db.add(new_request)
    g.db.commit()

    AuditService.log(
        g.db,
        "ACCESS_REQUESTED",
        "ACCESS_REQUEST",
        user_id=g.current_user.id,
        resource_id=new_request.id,
        details=f"User requested access to '{doc.document_name}'. Reason: {reason}"
    )

    NotificationService.notify(
        g.db,
        g.current_user.id,
        "Access Request Submitted",
        f"Your request to access '{doc.document_name}' has been submitted and is pending administrator review.",
        notif_type="info"
    )

    return api_response(True, "Access request submitted successfully.", {
        "request": new_request.to_dict()
    }, status_code=201)

@access_requests_bp.route('', methods=['GET'])
@token_required
def list_access_requests():
    """
    Lists access requests.
    Citizens view only their own requests.
    Administrators view all access requests across the platform.
    """
    query = g.db.query(AccessRequest)
    if g.current_user.role != 'admin':
        query = query.filter_by(user_id=g.current_user.id)

    status_filter = request.args.get('status')
    if status_filter and status_filter in ('Pending', 'Approved', 'Rejected'):
        query = query.filter_by(status=status_filter)

    requests_list = query.order_by(AccessRequest.request_date.desc()).all()
    return api_response(True, "Access requests retrieved.", {
        "requests": [req.to_dict() for req in requests_list],
        "count": len(requests_list)
    })

@access_requests_bp.route('/<request_id>', methods=['PUT'])
@admin_required
def review_access_request(request_id):
    """
    Administrator reviews (Approve or Reject) an IAM access request.
    """
    data = request.get_json() or {}
    new_status = data.get('status')
    admin_notes = data.get('admin_notes', '')

    if new_status not in ('Approved', 'Rejected'):
        return api_response(False, "Status must be either 'Approved' or 'Rejected'.", status_code=400)

    req = g.db.query(AccessRequest).filter_by(id=request_id).first()
    if not req:
        return api_response(False, "Access request not found.", status_code=404)

    req.status = new_status
    req.admin_notes = admin_notes
    req.reviewed_at = datetime.now(timezone.utc)
    req.reviewed_by = g.current_user.id

    g.db.commit()

    action_type = f"ACCESS_REQUEST_{new_status.upper()}"
    AuditService.log(
        g.db,
        action_type,
        "ACCESS_REQUEST",
        user_id=g.current_user.id,
        resource_id=req.id,
        details=f"Admin {new_status.lower()} access request for document '{req.document.document_name}' by user {req.user.name}."
    )

    notif_type = "success" if new_status == 'Approved' else "warning"
    NotificationService.notify(
        g.db,
        req.user_id,
        f"Access Request {new_status}",
        f"Your request to access '{req.document.document_name}' has been {new_status.lower()} by the administrator.{' Notes: ' + admin_notes if admin_notes else ''}",
        notif_type=notif_type,
        related_document_id=req.document_id
    )

    return api_response(True, f"Access request marked as {new_status}.", {
        "request": req.to_dict()
    })
