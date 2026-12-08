from flask import Blueprint, g
from app.models.notification import Notification
from app.middleware.auth_middleware import token_required
from app.utils.helpers import api_response

notifications_bp = Blueprint('notifications', __name__, url_prefix='/api/notifications')

@notifications_bp.route('', methods=['GET'])
@token_required
def get_user_notifications():
    """Retrieves authenticated user's notifications sorted with newest first."""
    notifs = g.db.query(Notification).filter_by(user_id=g.current_user.id).order_by(Notification.created_at.desc()).limit(30).all()
    unread_count = sum(1 for n in notifs if not n.is_read)
    return api_response(True, "Notifications retrieved.", {
        "notifications": [n.to_dict() for n in notifs],
        "unread_count": unread_count
    })

@notifications_bp.route('/<notif_id>/read', methods=['PUT'])
@token_required
def mark_notification_read(notif_id):
    """Marks a single notification as read."""
    notif = g.db.query(Notification).filter_by(id=notif_id, user_id=g.current_user.id).first()
    if not notif:
        return api_response(False, "Notification not found.", status_code=404)
    notif.is_read = True
    g.db.commit()
    return api_response(True, "Notification marked as read.", {"notification": notif.to_dict()})

@notifications_bp.route('/read-all', methods=['PUT'])
@token_required
def mark_all_notifications_read():
    """Marks all notifications of the user as read."""
    g.db.query(Notification).filter_by(user_id=g.current_user.id, is_read=False).update({"is_read": True})
    g.db.commit()
    return api_response(True, "All notifications marked as read.")
