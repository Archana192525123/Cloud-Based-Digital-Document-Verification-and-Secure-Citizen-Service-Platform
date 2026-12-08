import os
import hashlib
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from app.config import Config

class EncryptionService:
    """
    Military-grade authenticated encryption using AES-256-GCM.
    Each file encryption uses a freshly generated, cryptographically secure
    96-bit (12-byte) Initialization Vector (IV / Nonce).
    The ciphertext includes a 128-bit authentication tag to prevent tampering.
    """

    def __init__(self, key: bytes = None):
        self.key = key or Config.ENCRYPTION_KEY
        if len(self.key) != 32:
            raise ValueError(f"AES-256 requires a 32-byte key. Current length: {len(self.key)}")
        self.aesgcm = AESGCM(self.key)

    def encrypt(self, data: bytes, associated_data: bytes = None) -> bytes:
        """
        Encrypts plaintext bytes with AES-GCM.
        Returns: 12-byte nonce prepended to the ciphertext and auth tag.
        """
        nonce = os.urandom(12)  # Standard 96-bit nonce for AES-GCM
        ciphertext = self.aesgcm.encrypt(nonce, data, associated_data)
        # Store as [NONCE (12 bytes)] + [CIPHERTEXT + AUTH_TAG]
        return nonce + ciphertext

    def decrypt(self, encrypted_payload: bytes, associated_data: bytes = None) -> bytes:
        """
        Decrypts payload by extracting the 12-byte nonce and verifying integrity tag.
        Raises InvalidTag if ciphertext was tampered with or key is wrong.
        """
        if len(encrypted_payload) < 28:  # 12 nonce + 16 tag minimum
            raise ValueError("Invalid encrypted payload length.")
        
        nonce = encrypted_payload[:12]
        ciphertext = encrypted_payload[12:]
        return self.aesgcm.decrypt(nonce, ciphertext, associated_data)

    @staticmethod
    def calculate_sha256(data: bytes) -> str:
        """Computes SHA-256 hexadecimal checksum for data integrity validation."""
        hasher = hashlib.sha256()
        hasher.update(data)
        return hasher.hexdigest()

# Singleton instance
encryption_service = EncryptionService()
