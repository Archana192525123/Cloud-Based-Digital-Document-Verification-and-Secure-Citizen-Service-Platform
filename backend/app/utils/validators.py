import re
from app.config import Config

VALID_CATEGORIES = {
    'Identity Proof',
    'Address Proof',
    'Educational Certificates',
    'Income Certificate',
    'Other Supporting Documents'
}

MAGIC_BYTES = {
    'pdf': b'%PDF-',
    'png': b'\x89PNG\r\n\x1a\n',
    'jpg': b'\xff\xd8\xff',
    'jpeg': b'\xff\xd8\xff'
}

def validate_email(email: str) -> bool:
    if not email or len(email) > 150:
        return False
    regex = r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$'
    return bool(re.match(regex, email.strip()))

def validate_password_strength(password: str) -> tuple[bool, str]:
    if not password or len(password) < 6:
        return False, "Password must be at least 6 characters long."
    return True, ""

def validate_document_category(category: str) -> bool:
    return category in VALID_CATEGORIES

def validate_uploaded_file(filename: str, content: bytes, content_type: str = None) -> tuple[bool, str, str]:
    """
    Validates uploaded file against:
    1. Allowed file extension
    2. File size limit
    3. Magic byte signature inspection (prevent executable/spoofed extension uploads)
    
    Returns: (is_valid, error_message, detected_mime_type)
    """
    if not filename or '.' not in filename:
        return False, "File name must include a valid extension.", ""

    ext = filename.rsplit('.', 1)[1].lower()
    if ext not in Config.ALLOWED_EXTENSIONS:
        return False, f"File format '.{ext}' is not permitted. Allowed formats: PDF, JPG, JPEG, PNG.", ""

    # Check file size
    if len(content) == 0:
        return False, "Uploaded file cannot be empty.", ""
    if len(content) > Config.MAX_CONTENT_LENGTH:
        return False, f"File exceeds maximum allowed size of {Config.MAX_CONTENT_LENGTH // (1024 * 1024)} MB.", ""

    # Validate Magic Bytes
    if ext == 'pdf':
        if not content.startswith(MAGIC_BYTES['pdf']):
            return False, "File content does not match genuine PDF binary signature.", ""
        detected_mime = 'application/pdf'
    elif ext in ('jpg', 'jpeg'):
        if not content.startswith(MAGIC_BYTES['jpg']):
            return False, "File content does not match genuine JPEG binary signature.", ""
        detected_mime = 'image/jpeg'
    elif ext == 'png':
        if not content.startswith(MAGIC_BYTES['png']):
            return False, "File content does not match genuine PNG binary signature.", ""
        detected_mime = 'image/png'
    else:
        return False, "Unsupported file format.", ""

    return True, "", detected_mime
