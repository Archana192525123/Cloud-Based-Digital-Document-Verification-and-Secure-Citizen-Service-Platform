import os
import sys
from pathlib import Path
from datetime import datetime, timedelta, timezone

# Ensure backend root is in python path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.database import init_engine, init_db, SessionLocal
from app.models.user import User
from app.models.document import Document
from app.models.access_request import AccessRequest
from app.models.notification import Notification
from app.models.audit_log import AuditLog
from app.middleware.auth_middleware import hash_password
from app.services.encryption_service import encryption_service
from app.services.storage_service import storage_service

def seed():
    print("[SEED] Initializing database...")
    init_engine()
    init_db()
    db = SessionLocal()

    try:
        # 1. Seed Admin
        admin = db.query(User).filter_by(email='admin@securedoc.gov').first()
        if not admin:
            admin = User(
                id='usr-admin-001',
                name='System Administrator',
                email='admin@securedoc.gov',
                password_hash=hash_password('Admin@123456'),
                role='admin',
                phone='+18005550199',
                is_active=True
            )
            db.add(admin)
            print("  Created default admin: admin@securedoc.gov / Admin@123456")
        else:
            print("  Admin already exists.")

        # 2. Seed Citizens
        citizen1 = db.query(User).filter_by(email='citizen@example.com').first()
        if not citizen1:
            citizen1 = User(
                id='usr-citizen-001',
                name='Rahul Sharma',
                email='citizen@example.com',
                password_hash=hash_password('Citizen@123456'),
                role='citizen',
                phone='+919876543210',
                is_active=True
            )
            db.add(citizen1)
            print("  Created demo citizen 1: citizen@example.com / Citizen@123456")

        citizen2 = db.query(User).filter_by(email='priya.patel@example.com').first()
        if not citizen2:
            citizen2 = User(
                id='usr-citizen-002',
                name='Priya Patel',
                email='priya.patel@example.com',
                password_hash=hash_password('Citizen@123456'),
                role='citizen',
                phone='+919812345678',
                is_active=True
            )
            db.add(citizen2)
            print("  Created demo citizen 2: priya.patel@example.com / Citizen@123456")

        db.commit()

        # 3. Seed Sample Documents for citizen 1
        docs_count = db.query(Document).filter_by(user_id=citizen1.id).count()
        if docs_count == 0:
            sample_docs_data = [
                {
                    "name": "National Identity Card (Aadhaar / ID)",
                    "type": "Identity Proof",
                    "filename": "national_identity_card.pdf",
                    "mime": "application/pdf",
                    "dummy_bytes": b"%PDF-1.4\n%Fake PDF content for demonstration of secure encrypted storage.\n%%EOF",
                    "status": "VERIFIED",
                    "offset_hours": 48,
                    "duration_seconds": 124,
                    "rejection": None
                },
                {
                    "name": "Residential Utility Bill Proof",
                    "type": "Address Proof",
                    "filename": "electricity_bill_oct2026.pdf",
                    "mime": "application/pdf",
                    "dummy_bytes": b"%PDF-1.4\n%Fake Utility Bill for SecureDoc academic verification demo.\n%%EOF",
                    "status": "PENDING",
                    "offset_hours": 6,
                    "duration_seconds": None,
                    "rejection": None
                },
                {
                    "name": "Bachelor of Technology Degree Certificate",
                    "type": "Educational Certificates",
                    "filename": "btech_degree_certificate.pdf",
                    "mime": "application/pdf",
                    "dummy_bytes": b"%PDF-1.4\n%Fake Degree Certificate for secure verification.\n%%EOF",
                    "status": "VERIFIED",
                    "offset_hours": 24,
                    "duration_seconds": 185,
                    "rejection": None
                },
                {
                    "name": "Annual Family Income Certificate",
                    "type": "Income Certificate",
                    "filename": "income_certificate_2025_2026.pdf",
                    "mime": "application/pdf",
                    "dummy_bytes": b"%PDF-1.4\n%Fake Income Certificate for SecureDoc demo.\n%%EOF",
                    "status": "REJECTED",
                    "offset_hours": 12,
                    "duration_seconds": 92,
                    "rejection": "Document seal is illegible. Please upload a clear high-resolution scanned copy."
                }
            ]

            now = datetime.now(timezone.utc)
            for item in sample_docs_data:
                upload_time = now - timedelta(hours=item["offset_hours"])
                raw_bytes = item["dummy_bytes"]
                sha256 = encryption_service.calculate_sha256(raw_bytes)
                
                # Encrypt
                aad = f"user:{citizen1.id}|name:{item['name']}".encode('utf-8')
                enc_bytes = encryption_service.encrypt(raw_bytes, associated_data=aad)

                doc = Document(
                    user_id=citizen1.id,
                    document_name=item["name"],
                    document_type=item["type"],
                    original_filename=item["filename"],
                    file_size=len(raw_bytes),
                    mime_type=item["mime"],
                    storage_reference="",
                    encryption_algorithm="AES-256-GCM",
                    file_hash_sha256=sha256,
                    verification_status=item["status"],
                    rejection_reason=item["rejection"],
                    upload_timestamp=upload_time
                )
                db.add(doc)
                db.flush()

                # Save encrypted file
                storage_ref = storage_service.save(doc.id, enc_bytes, item["filename"])
                doc.storage_reference = storage_ref

                if item["status"] != "PENDING":
                    doc.verification_start_time = upload_time + timedelta(seconds=10)
                    doc.verification_completion_time = upload_time + timedelta(seconds=item["duration_seconds"])
                    doc.verification_duration_seconds = item["duration_seconds"]
                    doc.verified_by = admin.id

                db.commit()

            print("  Seeded 4 sample documents with varied statuses (Verified, Pending, Rejected).")

        # 4. Seed Access Request
        first_doc = db.query(Document).filter_by(user_id=citizen1.id).first()
        if first_doc:
            existing_req = db.query(AccessRequest).filter_by(user_id=citizen1.id, document_id=first_doc.id).first()
            if not existing_req:
                req = AccessRequest(
                    user_id=citizen1.id,
                    document_id=first_doc.id,
                    reason="Required for municipal housing scheme verification application.",
                    status="Pending",
                    request_date=datetime.now(timezone.utc) - timedelta(hours=3)
                )
                db.add(req)
                db.commit()
                print("  Seeded sample IAM access request.")

        # 5. Seed Initial Audit Logs
        AuditLog_count = db.query(AuditLog).count()
        if AuditLog_count == 0:
            db.add(AuditLog(
                user_id=admin.id,
                action="SYSTEM_INITIALIZATION",
                resource_type="SYSTEM",
                resource_id="securedoc_db",
                details="System bootstrap executed successfully.",
                ip_address="127.0.0.1",
                user_agent="System Initializer"
            ))
            db.commit()
            print("  Seeded audit log entry.")

        # 6. Seed Sample Notifications
        notif_count = db.query(Notification).filter_by(user_id=citizen1.id).count()
        if notif_count == 0:
            db.add(Notification(
                user_id=citizen1.id,
                title="Welcome to SecureDoc",
                message="Your digital document vault is ready. Upload your certificates to get started.",
                type="info"
            ))
            db.add(Notification(
                user_id=citizen1.id,
                title="Document Verified",
                message="Your 'National Identity Card' was verified by administrator.",
                type="success"
            ))
            db.commit()
            print("  Seeded citizen notifications.")

        print("[SEED] Seeding completed successfully.")

    except Exception as e:
        db.rollback()
        print(f"[SEED ERROR] {e}")
        raise
    finally:
        db.close()

if __name__ == '__main__':
    seed()
