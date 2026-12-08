from flask import jsonify

def api_response(success: bool, message: str = "", data: any = None, status_code: int = 200, error: str = None):
    payload = {
        "success": success,
        "message": message,
        "data": data
    }
    if error:
        payload["error"] = error
    return jsonify(payload), status_code
