import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base

def utc_now():
    return datetime.now(timezone.utc)

class AccessRequest(Base):
    __tablename__ = 'access_requests'

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    document_id = Column(String(36), ForeignKey('documents.id', ondelete='CASCADE'), nullable=False, index=True)
    reason = Column(Text, nullable=False)
    status = Column(String(20), default='Pending', nullable=False, index=True)  # Pending, Approved, Rejected
    admin_notes = Column(Text, nullable=True)
    request_date = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    reviewed_by = Column(String(36), ForeignKey('users.id', ondelete='SET NULL'), nullable=True)

    # Relationships
    user = relationship("User", back_populates="access_requests", foreign_keys=[user_id])
    document = relationship("Document", back_populates="access_requests", foreign_keys=[document_id])
    reviewer = relationship("User", foreign_keys=[reviewed_by])

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "document_id": self.document_id,
            "document_name": self.document.document_name if self.document else None,
            "document_type": self.document.document_type if self.document else None,
            "reason": self.reason,
            "status": self.status,
            "admin_notes": self.admin_notes,
            "request_date": self.request_date.isoformat() if self.request_date else None,
            "reviewed_at": self.reviewed_at.isoformat() if self.reviewed_at else None,
            "reviewed_by": self.reviewed_by,
            "reviewer_name": self.reviewer.name if self.reviewer else None,
            "user_name": self.user.name if self.user else None,
            "user_email": self.user.email if self.user else None
        }
