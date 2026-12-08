import logging
from app.models.notification import Notification

logger = logging.getLogger(__name__)

class NotificationService:
    @staticmethod
    def notify(db, user_id: str, title: str, message: str, notif_type: str = 'info', related_document_id: str = None):
        """
        Creates an in-app notification for a user.
        """
        try:
            notif = Notification(
                user_id=user_id,
                title=title,
                message=message,
                type=notif_type,
                related_document_id=related_document_id
            )
            db.add(notif)
            db.commit()
            logger.info(f"[NOTIF] Dispatched notification to user {user_id}: {title}")
            return notif
        except Exception as e:
            db.rollback()
            logger.error(f"Failed to create notification: {e}")
            return None
