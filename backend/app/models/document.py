import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, BigInteger, Integer, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base

def utc_now():
    return datetime.now(timezone.utc)

class Document(Base):
    __tablename__ = 'documents'

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    document_name = Column(String(255), nullable=False)
    document_type = Column(String(100), nullable=False)  # Identity Proof, Address Proof, etc.
    original_filename = Column(String(255), nullable=False)
    file_size = Column(BigInteger, nullable=False)
    mime_type = Column(String(100), nullable=False)
    storage_reference = Column(String(500), nullable=False)
    encryption_algorithm = Column(String(50), default='AES-256-GCM', nullable=False)
    file_hash_sha256 = Column(String(64), nullable=False)
    verification_status = Column(String(20), default='PENDING', nullable=False, index=True)  # PENDING, VERIFIED, REJECTED
    rejection_reason = Column(Text, nullable=True)
    upload_timestamp = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    verification_start_time = Column(DateTime(timezone=True), nullable=True)
    verification_completion_time = Column(DateTime(timezone=True), nullable=True)
    verification_duration_seconds = Column(Integer, nullable=True)
    verified_by = Column(String(36), ForeignKey('users.id', ondelete='SET NULL'), nullable=True)

    # Relationships
    owner = relationship("User", back_populates="documents", foreign_keys=[user_id])
    verifier = relationship("User", foreign_keys=[verified_by])
    access_requests = relationship("AccessRequest", back_populates="document", cascade="all, delete-orphan")

    def format_duration(self):
        if self.verification_duration_seconds is None:
            return None
        secs = self.verification_duration_seconds
        if secs < 60:
            return f"{secs}s"
        mins = secs // 60
        rem_secs = secs % 60
        if mins < 60:
            return f"{mins}m {rem_secs}s"
        hours = mins // 60
        rem_mins = mins % 60
        return f"{hours}h {rem_mins}m"

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "document_name": self.document_name,
            "document_type": self.document_type,
            "original_filename": self.original_filename,
            "file_size": self.file_size,
            "mime_type": self.mime_type,
            "encryption_algorithm": self.encryption_algorithm,
            "file_hash_sha256": self.file_hash_sha256,
            "verification_status": self.verification_status,
            "rejection_reason": self.rejection_reason,
            "upload_timestamp": self.upload_timestamp.isoformat() if self.upload_timestamp else None,
            "verification_start_time": self.verification_start_time.isoformat() if self.verification_start_time else None,
            "verification_completion_time": self.verification_completion_time.isoformat() if self.verification_completion_time else None,
            "verification_duration_seconds": self.verification_duration_seconds,
            "verification_duration_formatted": self.format_duration(),
            "verified_by": self.verified_by,
            "verifier_name": self.verifier.name if self.verifier else None,
            "owner_name": self.owner.name if self.owner else None,
            "owner_email": self.owner.email if self.owner else None
        }
