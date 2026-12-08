import logging
from abc import ABC, abstractmethod
from pathlib import Path
import requests
from app.config import Config

logger = logging.getLogger(__name__)


class BaseStorageService(ABC):
    @property
    @abstractmethod
    def active_backend_name(self) -> str:
        """Returns the effective storage backend identifier."""
        pass

    @abstractmethod
    def save(self, file_id: str, encrypted_bytes: bytes, original_filename: str) -> str:
        """Saves encrypted data and returns a unique storage reference identifier."""
        pass

    @abstractmethod
    def retrieve(self, storage_reference: str) -> bytes:
        """Retrieves raw encrypted bytes from storage reference."""
        pass

    @abstractmethod
    def delete(self, storage_reference: str) -> bool:
        """Deletes encrypted file from storage backend."""
        pass


class LocalStorageService(BaseStorageService):
    def __init__(self, base_folder: Path = None):
        self.base_folder = base_folder or Config.UPLOAD_FOLDER
        self.base_folder.mkdir(parents=True, exist_ok=True)

    @property
    def active_backend_name(self) -> str:
        return 'local'

    def save(self, file_id: str, encrypted_bytes: bytes, original_filename: str) -> str:
        safe_filename = f"{file_id}.enc"
        target_path = self.base_folder / safe_filename
        with open(target_path, "wb") as f:
            f.write(encrypted_bytes)
        logger.info(f"Stored encrypted file locally: {target_path} ({len(encrypted_bytes)} bytes)")
        return str(target_path.resolve())

    def retrieve(self, storage_reference: str) -> bytes:
        path = Path(storage_reference)
        if not path.is_absolute():
            path = self.base_folder / storage_reference
        if not path.exists():
            raise FileNotFoundError(f"Storage reference not found: {storage_reference}")
        with open(path, "rb") as f:
            return f.read()

    def delete(self, storage_reference: str) -> bool:
        try:
            path = Path(storage_reference)
            if not path.is_absolute():
                path = self.base_folder / storage_reference
            if path.exists():
                path.unlink()
                return True
        except Exception as e:
            logger.error(f"Error deleting file {storage_reference}: {e}")
        return False


class SupabaseStorageService(BaseStorageService):
    """
    Supabase Storage Provider for AES-256-GCM encrypted document blobs.
    Uploads ciphertext to a private Supabase Storage bucket via the Storage REST API.
    Falls back gracefully to LocalStorageService if Supabase credentials are missing
    or the Storage API is unreachable.
    """

    def __init__(
        self,
        supabase_url: str = None,
        service_role_key: str = None,
        bucket: str = None,
        fallback: LocalStorageService = None,
    ):
        self.supabase_url = (supabase_url if supabase_url is not None else Config.SUPABASE_URL).strip().rstrip('/')
        if service_role_key is not None:
            resolved_key = service_role_key.strip()
        else:
            resolved_key = (
                Config.SUPABASE_STORAGE_KEY
                or Config.SUPABASE_SERVICE_ROLE_KEY
                or Config.SUPABASE_SECRET_KEY
            ).strip()
        self.service_role_key = resolved_key
        self.bucket = (bucket if bucket is not None else Config.SUPABASE_STORAGE_BUCKET).strip() or 'securedoc-citizen-vault'
        self.fallback = fallback or LocalStorageService()
        self.enabled = Config.is_supabase_storage_configured(self.supabase_url, self.service_role_key)
        self._bucket_checked = False

        if self.enabled:
            logger.info(f"Supabase Storage configured for private bucket: {self.bucket}")
        else:
            logger.info("Supabase Storage credentials not configured. Using local encrypted vault fallback.")

    @property
    def active_backend_name(self) -> str:
        return 'supabase' if self.enabled else 'local_fallback'

    def _headers(self, content_type: str = None) -> dict:
        headers = {
            'apikey': self.service_role_key,
        }
        # New Supabase secret keys (sb_secret_...) are non-JWT keys and must be sent via
        # apikey only; legacy service_role JWTs (eyJ...) also require Bearer authorization.
        if not self.service_role_key.startswith(('sb_secret_', 'sb_publishable_')):
            headers['Authorization'] = f'Bearer {self.service_role_key}'
        if content_type:
            headers['Content-Type'] = content_type
        return headers

    def _ensure_bucket(self) -> None:
        if not self.enabled or self._bucket_checked:
            return
        bucket_url = f"{self.supabase_url}/storage/v1/bucket/{self.bucket}"
        resp = requests.get(bucket_url, headers=self._headers(), timeout=10)
        if resp.status_code == 200:
            self._bucket_checked = True
            return
        if resp.status_code in (400, 404):
            create_url = f"{self.supabase_url}/storage/v1/bucket"
            create_resp = requests.post(
                create_url,
                headers=self._headers('application/json'),
                json={'id': self.bucket, 'name': self.bucket, 'public': False},
                timeout=10,
            )
            if create_resp.status_code in (200, 201, 409):
                self._bucket_checked = True
                logger.info(f"Verified/created private Supabase bucket: {self.bucket}")

    def save(self, file_id: str, encrypted_bytes: bytes, original_filename: str) -> str:
        if not self.enabled:
            return self.fallback.save(file_id, encrypted_bytes, original_filename)

        object_path = f"documents/{file_id}.enc"
        upload_url = f"{self.supabase_url}/storage/v1/object/{self.bucket}/{object_path}"
        headers = self._headers('application/octet-stream')
        headers['x-upsert'] = 'true'

        try:
            self._ensure_bucket()
            resp = requests.post(upload_url, headers=headers, data=encrypted_bytes, timeout=20)
            if resp.status_code in (200, 201):
                logger.info(f"Stored encrypted file in Supabase Storage: {self.bucket}/{object_path} ({len(encrypted_bytes)} bytes)")
                return f"supabase://{self.bucket}/{object_path}"

            logger.warning(
                f"Supabase Storage upload failed ({resp.status_code}: {resp.text[:200]}). "
                "Falling back to local encrypted vault."
            )
        except requests.RequestException as e:
            logger.warning(f"Supabase Storage unreachable ({e}). Falling back to local encrypted vault.")

        return self.fallback.save(file_id, encrypted_bytes, original_filename)

    def retrieve(self, storage_reference: str) -> bytes:
        if storage_reference.startswith("supabase://"):
            if not self.enabled:
                raise RuntimeError("Cannot retrieve Supabase Storage object without SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY.")
            bucket, object_path = storage_reference[len("supabase://"):].split("/", 1)
            download_url = f"{self.supabase_url}/storage/v1/object/authenticated/{bucket}/{object_path}"
            resp = requests.get(download_url, headers=self._headers(), timeout=20)
            if resp.status_code == 200:
                return resp.content
            if resp.status_code in (400, 404):
                raise FileNotFoundError(f"Supabase Storage object not found: {storage_reference}")
            raise RuntimeError(f"Supabase Storage retrieval failed ({resp.status_code}): {resp.text[:200]}")

        return self.fallback.retrieve(storage_reference)

    def delete(self, storage_reference: str) -> bool:
        if storage_reference.startswith("supabase://"):
            if not self.enabled:
                return False
            bucket, object_path = storage_reference[len("supabase://"):].split("/", 1)
            delete_url = f"{self.supabase_url}/storage/v1/object/{bucket}"
            try:
                resp = requests.delete(
                    delete_url,
                    headers=self._headers('application/json'),
                    json={'prefixes': [object_path]},
                    timeout=15,
                )
                return resp.status_code in (200, 204)
            except requests.RequestException as e:
                logger.error(f"Error deleting Supabase Storage object {storage_reference}: {e}")
                return False

        return self.fallback.delete(storage_reference)


class S3StorageService(BaseStorageService):
    """
    Production Cloud S3 Storage Provider.
    Can be enabled by setting STORAGE_BACKEND=s3 and providing AWS credentials.
    Falls back gracefully to local storage if AWS credentials or boto3 are absent.
    """
    def __init__(self):
        self.bucket = Config.AWS_S3_BUCKET_NAME
        self.fallback = LocalStorageService()
        self.s3_client = None

        try:
            import boto3
            if Config.AWS_ACCESS_KEY_ID and Config.AWS_SECRET_ACCESS_KEY:
                self.s3_client = boto3.client(
                    's3',
                    aws_access_key_id=Config.AWS_ACCESS_KEY_ID,
                    aws_secret_access_key=Config.AWS_SECRET_ACCESS_KEY,
                    region_name=Config.AWS_REGION
                )
                logger.info(f"S3 Cloud Storage initialized for bucket: {self.bucket}")
            else:
                logger.info("AWS S3 credentials not provided. Using secure local file vault fallback.")
        except ImportError:
            logger.info("boto3 package not installed. Using local encrypted file vault.")

    @property
    def active_backend_name(self) -> str:
        return 's3' if self.s3_client else 'local_fallback'

    def save(self, file_id: str, encrypted_bytes: bytes, original_filename: str) -> str:
        if self.s3_client:
            s3_key = f"documents/{file_id}.enc"
            self.s3_client.put_object(
                Bucket=self.bucket,
                Key=s3_key,
                Body=encrypted_bytes,
                ContentType='application/octet-stream',
                Metadata={'original_filename': original_filename}
            )
            return f"s3://{self.bucket}/{s3_key}"
        return self.fallback.save(file_id, encrypted_bytes, original_filename)

    def retrieve(self, storage_reference: str) -> bytes:
        if storage_reference.startswith("s3://") and self.s3_client:
            parts = storage_reference.replace("s3://", "").split("/", 1)
            bucket = parts[0]
            key = parts[1]
            response = self.s3_client.get_object(Bucket=bucket, Key=key)
            return response['Body'].read()
        return self.fallback.retrieve(storage_reference)

    def delete(self, storage_reference: str) -> bool:
        if storage_reference.startswith("s3://") and self.s3_client:
            parts = storage_reference.replace("s3://", "").split("/", 1)
            self.s3_client.delete_object(Bucket=parts[0], Key=parts[1])
            return True
        return self.fallback.delete(storage_reference)


def get_storage_service() -> BaseStorageService:
    if Config.STORAGE_BACKEND == 'supabase':
        return SupabaseStorageService()
    if Config.STORAGE_BACKEND == 's3':
        return S3StorageService()
    return LocalStorageService()


storage_service = get_storage_service()
