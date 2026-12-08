import io
from datetime import datetime, timezone
from flask import Blueprint, request, g, send_file
from werkzeug.utils import secure_filename
from app.models.document import Document
from app.models.access_request import AccessRequest
from app.middleware.auth_middleware import token_required
from app.services.encryption_service import encryption_service
from app.services.storage_service import storage_service
from app.services.audit_service import AuditService
from app.services.notification_service import NotificationService
from app.utils.validators import validate_uploaded_file, validate_document_category
from app.utils.helpers import api_response

documents_bp = Blueprint('documents', __name__, url_prefix='/api/documents')

@documents_bp.route('/upload', methods=['POST'])
@token_required
def upload_document():
    """
    Module 1 & 2: Secure document uploading with format validation,
    AES-256-GCM encryption at rest, and default PENDING verification status.
    """
    if 'file' not in request.files:
        return api_response(False, "No file payload found in upload request.", status_code=400)

    file = request.files['file']
    if not file or not file.filename:
        return api_response(False, "No file selected for upload.", status_code=400)

    document_name = (request.form.get('document_name') or '').strip()
    document_type = (request.form.get('document_type') or '').strip()

    if not document_name:
        return api_response(False, "Document name or description is required.", status_code=400)

    if not validate_document_category(document_type):
        return api_response(
            False,
            f"Invalid document type. Allowed types: 'Identity Proof', 'Address Proof', 'Educational Certificates', 'Income Certificate', 'Other Supporting Documents'.",
            status_code=400
        )

    # Read binary content into memory for validation & encryption
    raw_content = file.read()
    orig_filename = secure_filename(file.filename) or "document"
    
    # Run comprehensive multi-tier file validation (extension + magic bytes + size)
    is_valid, err_msg, detected_mime = validate_uploaded_file(orig_filename, raw_content, file.content_type)
    if not is_valid:
        return api_response(False, err_msg, status_code=400)

    try:
        # Calculate SHA-256 integrity hash before encryption
        sha256_hash = encryption_service.calculate_sha256(raw_content)

        # Encrypt the raw bytes using authenticated AES-256-GCM
        # Associated data binds user_id and document_name to prevent cross-account tampering
        aad = f"user:{g.current_user.id}|name:{document_name}".encode('utf-8')
        encrypted_bytes = encryption_service.encrypt(raw_content, associated_data=aad)

        # Create Document database record first to acquire document ID
        new_doc = Document(
            user_id=g.current_user.id,
            document_name=document_name,
            document_type=document_type,
            original_filename=orig_filename,
            file_size=len(raw_content),
            mime_type=detected_mime,
            storage_reference="",
            encryption_algorithm="AES-256-GCM",
            file_hash_sha256=sha256_hash,
            verification_status="PENDING",
            upload_timestamp=datetime.now(timezone.utc)
        )

        g.db.add(new_doc)
        g.db.flush()  # Populates new_doc.id

        # Save encrypted file to storage service (local encrypted storage / cloud S3)
        storage_ref = storage_service.save(new_doc.id, encrypted_bytes, orig_filename)
        new_doc.storage_reference = storage_ref
        g.db.commit()

        # Audit log and notify citizen
        AuditService.log(
            g.db,
            "DOCUMENT_UPLOADED",
            "DOCUMENT",
            user_id=g.current_user.id,
            resource_id=new_doc.id,
            details=f"Uploaded '{document_name}' ({orig_filename}, {len(raw_content)} bytes). Status: PENDING"
        )
        NotificationService.notify(
            g.db,
            g.current_user.id,
            "Document Uploaded Successfully",
            f"Your document '{document_name}' has been securely uploaded and encrypted. It is now awaiting administrator verification.",
            notif_type="info",
            related_document_id=new_doc.id
        )

        return api_response(True, "Document uploaded and encrypted successfully.", {
            "document": new_doc.to_dict()
        }, status_code=201)

    except Exception as e:
        g.db.rollback()
        return api_response(False, "Failed to upload and secure document.", status_code=500, error=str(e))

@documents_bp.route('', methods=['GET'])
@token_required
def list_documents():
    """
    Returns list of documents.
    Citizens only receive their own authorized documents.
    Administrators can see all submitted documents with filter options.
    """
    status_filter = request.args.get('status')
    type_filter = request.args.get('type')
    search_query = request.args.get('q', '').strip().lower()

    query = g.db.query(Document)

    # Role-Based Access Control
    if g.current_user.role != 'admin':
        query = query.filter_by(user_id=g.current_user.id)

    if status_filter and status_filter.upper() in ('PENDING', 'VERIFIED', 'REJECTED'):
        query = query.filter(Document.verification_status == status_filter.upper())

    if type_filter and validate_document_category(type_filter):
        query = query.filter(Document.document_type == type_filter)

    if search_query:
        query = query.filter(Document.document_name.ilike(f"%{search_query}%"))

    documents = query.order_by(Document.upload_timestamp.desc()).all()

    return api_response(True, "Documents retrieved.", {
        "documents": [doc.to_dict() for doc in documents],
        "count": len(documents)
    })

@documents_bp.route('/<doc_id>', methods=['GET'])
@token_required
def get_document_details(doc_id):
    """
    Retrieves document metadata with strict ownership/IAM access checks.
    """
    doc = g.db.query(Document).filter_by(id=doc_id).first()
    if not doc:
        return api_response(False, "Document not found.", status_code=404)

    # Check access permission: Owner, Admin, or Approved Access Request
    is_owner = (doc.user_id == g.current_user.id)
    is_admin = (g.current_user.role == 'admin')
    has_approved_access = False
    if not is_owner and not is_admin:
        access_grant = g.db.query(AccessRequest).filter_by(
            document_id=doc.id,
            user_id=g.current_user.id,
            status='Approved'
        ).first()
        has_approved_access = bool(access_grant)

    if not (is_owner or is_admin or has_approved_access):
        return api_response(False, "Unauthorized access. You do not have permission to view this document.", status_code=403)

    return api_response(True, "Document metadata retrieved.", {
        "document": doc.to_dict()
    })

@documents_bp.route('/<doc_id>/download', methods=['GET'])
@token_required
def download_document(doc_id):
    """
    Secure document download:
    Retrieves AES-256-GCM encrypted file, decrypts in-memory, verifies SHA-256 hash,
    and safely streams file to the authorized user.
    """
    doc = g.db.query(Document).filter_by(id=doc_id).first()
    if not doc:
        return api_response(False, "Document not found.", status_code=404)

    is_owner = (doc.user_id == g.current_user.id)
    is_admin = (g.current_user.role == 'admin')
    has_approved_access = False
    if not is_owner and not is_admin:
        access_grant = g.db.query(AccessRequest).filter_by(
            document_id=doc.id,
            user_id=g.current_user.id,
            status='Approved'
        ).first()
        has_approved_access = bool(access_grant)

    if not (is_owner or is_admin or has_approved_access):
        AuditService.log(g.db, "UNAUTHORIZED_DOWNLOAD_ATTEMPT", "DOCUMENT", user_id=g.current_user.id, resource_id=doc.id, details="Unauthorized file download attempt blocked")
        return api_response(False, "Access denied. You are not authorized to download this document.", status_code=403)

    try:
        # Retrieve encrypted bytes from storage backend
        encrypted_data = storage_service.retrieve(doc.storage_reference)

        # Decrypt payload using authenticated AES-GCM
        aad = f"user:{doc.user_id}|name:{doc.document_name}".encode('utf-8')
        decrypted_bytes = encryption_service.decrypt(encrypted_data, associated_data=aad)

        # Verify integrity against original stored SHA-256
        current_hash = encryption_service.calculate_sha256(decrypted_bytes)
        if current_hash != doc.file_hash_sha256:
            AuditService.log(g.db, "INTEGRITY_CHECK_FAILED", "DOCUMENT", user_id=g.current_user.id, resource_id=doc.id, details="SHA-256 hash mismatch during decryption")
            return api_response(False, "Security alert: Document integrity check failed.", status_code=500)

        # Audit successful download
        AuditService.log(
            g.db,
            "DOCUMENT_DOWNLOADED",
            "DOCUMENT",
            user_id=g.current_user.id,
            resource_id=doc.id,
            details=f"Downloaded '{doc.original_filename}' ({len(decrypted_bytes)} bytes)"
        )

        as_attachment = request.args.get('view') != '1'

        return send_file(
            io.BytesIO(decrypted_bytes),
            mimetype=doc.mime_type,
            as_attachment=as_attachment,
            download_name=doc.original_filename
        )

    except Exception as e:
        return api_response(False, "Error decrypting or retrieving file.", status_code=500, error=str(e))
