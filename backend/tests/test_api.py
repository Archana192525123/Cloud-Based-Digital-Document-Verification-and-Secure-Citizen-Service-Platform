import io
import json
import os
import sys
import tempfile
from pathlib import Path
import unittest
from unittest.mock import MagicMock, patch

import requests
from sqlalchemy import create_engine

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import _resolve_cors_origin, create_app
from app.config import Config, build_supabase_database_url, normalize_database_url
from app.database import init_engine, init_db, SessionLocal, resolve_sqlalchemy_url
from app.services.storage_service import LocalStorageService, SupabaseStorageService

from app.models.user import User
from app.models.document import Document
from app.services.encryption_service import encryption_service

class SecureDocAPITestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.client = self.app.test_client()
        self.db = SessionLocal()

    def tearDown(self):
        self.db.close()

    def test_01_health_check(self):
        res = self.client.get('/api/health')
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data['success'])
        self.assertIn('AES-256-GCM', data['data']['encryption'])
        self.assertIn('database_backend', data['data'])
        self.assertIn('storage_backend', data['data'])

    def test_02_citizen_login(self):
        res = self.client.post('/api/auth/login', json={
            'email': 'citizen@example.com',
            'password': 'Citizen@123456'
        })
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data['success'])
        self.assertIn('token', data['data'])
        self.assertEqual(data['data']['user']['role'], 'citizen')

    def test_03_admin_login(self):
        res = self.client.post('/api/auth/login', json={
            'email': 'admin@securedoc.gov',
            'password': 'Admin@123456'
        })
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data['success'])
        self.assertIn('token', data['data'])
        self.assertEqual(data['data']['user']['role'], 'admin')

    def test_04_encryption_and_decryption(self):
        test_payload = b"Top secret academic credential verification payload."
        aad = b"user:usr-123|name:test"
        encrypted = encryption_service.encrypt(test_payload, associated_data=aad)
        self.assertNotEqual(test_payload, encrypted)
        decrypted = encryption_service.decrypt(encrypted, associated_data=aad)
        self.assertEqual(test_payload, decrypted)

    def test_05_document_upload_and_verification_workflow(self):
        # 1. Login Citizen
        c_res = self.client.post('/api/auth/login', json={
            'email': 'citizen@example.com',
            'password': 'Citizen@123456'
        })
        c_token = c_res.get_json()['data']['token']

        # 2. Upload valid PDF (use isolated temp local vault so tests never write to live cloud buckets)
        dummy_pdf = io.BytesIO(b"%PDF-1.4\n%Academic Document Verification Test Content\n%%EOF")
        with tempfile.TemporaryDirectory() as tmp_uploads:
            with patch('app.routes.documents.storage_service', LocalStorageService(base_folder=Path(tmp_uploads))):
                upload_res = self.client.post(
                    '/api/documents/upload',
                    headers={'Authorization': f'Bearer {c_token}'},
                    data={
                        'file': (dummy_pdf, 'academic_certificate.pdf'),
                        'document_name': 'Official Degree Transcript',
                        'document_type': 'Educational Certificates'
                    },
                    content_type='multipart/form-data'
                )
                self.assertEqual(upload_res.status_code, 201)
                doc_data = upload_res.get_json()['data']['document']
                doc_id = doc_data['id']
                self.assertEqual(doc_data['verification_status'], 'PENDING')

                # 3. Verify Citizen cannot call Admin verify endpoint (RBAC check)
                fail_verify = self.client.put(
                    f'/api/admin/documents/{doc_id}/verify',
                    headers={'Authorization': f'Bearer {c_token}'}
                )
                self.assertEqual(fail_verify.status_code, 403)

                # 4. Login Admin
                a_res = self.client.post('/api/auth/login', json={
                    'email': 'admin@securedoc.gov',
                    'password': 'Admin@123456'
                })
                a_token = a_res.get_json()['data']['token']

                # 5. Admin verifies document
                verify_res = self.client.put(
                    f'/api/admin/documents/{doc_id}/verify',
                    headers={'Authorization': f'Bearer {a_token}'}
                )
                self.assertEqual(verify_res.status_code, 200)
                v_doc = verify_res.get_json()['data']['document']
                self.assertEqual(v_doc['verification_status'], 'VERIFIED')
                self.assertIsNotNone(v_doc['verification_duration_seconds'])

                # 6. Citizen downloads verified document
                dl_res = self.client.get(
                    f'/api/documents/{doc_id}/download',
                    headers={'Authorization': f'Bearer {c_token}'}
                )
                self.assertEqual(dl_res.status_code, 200)
                self.assertTrue(dl_res.data.startswith(b"%PDF-1.4"))

    def test_06_dashboard_dynamic_statistics(self):
        # Citizen dashboard
        c_res = self.client.post('/api/auth/login', json={
            'email': 'citizen@example.com',
            'password': 'Citizen@123456'
        })
        c_token = c_res.get_json()['data']['token']
        c_dash = self.client.get('/api/dashboard/citizen', headers={'Authorization': f'Bearer {c_token}'})
        self.assertEqual(c_dash.status_code, 200)
        c_metrics = c_dash.get_json()['data']['metrics']
        self.assertGreaterEqual(c_metrics['total_uploaded'], 1)

        # Admin dashboard
        a_res = self.client.post('/api/auth/login', json={
            'email': 'admin@securedoc.gov',
            'password': 'Admin@123456'
        })
        a_token = a_res.get_json()['data']['token']
        a_dash = self.client.get('/api/dashboard/admin', headers={'Authorization': f'Bearer {a_token}'})
        self.assertEqual(a_dash.status_code, 200)
        a_metrics = a_dash.get_json()['data']['metrics']
        self.assertGreaterEqual(a_metrics['total_citizens'], 1)
        self.assertGreaterEqual(a_metrics['total_documents'], 1)

        a_analytics = self.client.get('/api/admin/analytics', headers={'Authorization': f'Bearer {a_token}'})
        self.assertEqual(a_analytics.status_code, 200)
        self.assertIsInstance(a_analytics.get_json()['data']['average_verification_seconds'], (int, float))

    def test_07_supabase_database_url_resolution(self):
        # Placeholder and empty URLs resolve to empty string for SQLite fallback
        self.assertEqual(normalize_database_url(''), '')
        self.assertEqual(
            normalize_database_url('postgresql://postgres.[PROJECT-REF]:[YOUR-DB-PASSWORD]@aws-0-us-east-1.pooler.supabase.com:6543/postgres'),
            ''
        )

        # Legacy postgres:// scheme normalizes to postgresql:// and enforces SSL for Supabase hosts
        raw_url = 'postgres://postgres.abcd1234:secret@aws-0-ap-south-1.pooler.supabase.com:6543/postgres'
        resolved_url, kwargs, label = resolve_sqlalchemy_url(raw_url)
        self.assertTrue(resolved_url.startswith('postgresql://'))
        self.assertEqual(label, 'supabase_postgresql')
        self.assertEqual(kwargs['connect_args'].get('sslmode'), 'require')

        # Verify SQLAlchemy + psycopg2 driver can construct an engine cleanly
        pg_engine = create_engine(resolved_url, **kwargs)
        self.assertEqual(pg_engine.dialect.name, 'postgresql')
        pg_engine.dispose()

        # Verify component-based SUPABASE_DB_* builder URL-encodes special characters
        with patch.dict(os.environ, {
            'DATABASE_URL': '',
            'SUPABASE_DB_HOST': 'aws-0-us-east-1.pooler.supabase.com',
            'SUPABASE_DB_PORT': '6543',
            'SUPABASE_DB_USER': 'postgres.abcd1234',
            'SUPABASE_DB_PASSWORD': 'p@ss#word/123',
            'SUPABASE_DB_NAME': 'postgres',
            'SUPABASE_DB_SSLMODE': 'require',
        }):
            built_url = build_supabase_database_url()
            self.assertIn('p%40ss%23word%2F123', built_url)
            self.assertTrue(built_url.startswith('postgresql://postgres.abcd1234:'))

    def test_08_supabase_storage_adapter_and_fallback(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            local_fallback = LocalStorageService(base_folder=Path(tmpdir))

            # 1. Unconfigured Supabase Storage falls back to local disk
            unconfigured = SupabaseStorageService('', '', 'securedoc-citizen-vault', fallback=local_fallback)
            self.assertEqual(unconfigured.active_backend_name, 'local_fallback')
            ref = unconfigured.save('doc-local-1', b'encrypted-blob', 'test.pdf')
            self.assertTrue(Path(ref).exists())
            self.assertEqual(unconfigured.retrieve(ref), b'encrypted-blob')
            self.assertTrue(unconfigured.delete(ref))

            # 2. Configured Supabase Storage calls Storage REST API
            configured = SupabaseStorageService(
                'https://demo123.supabase.co',
                'ey-service-role-test-key',
                'securedoc-citizen-vault',
                fallback=local_fallback
            )
            self.assertEqual(configured.active_backend_name, 'supabase')

            with patch('app.services.storage_service.requests.get') as mock_get, \
                 patch('app.services.storage_service.requests.post') as mock_post, \
                 patch('app.services.storage_service.requests.delete') as mock_delete:

                bucket_missing = MagicMock(status_code=404)
                download_ok = MagicMock(status_code=200, content=b'supabase-ciphertext')
                mock_get.side_effect = [bucket_missing, download_ok]

                bucket_created = MagicMock(status_code=201)
                upload_ok = MagicMock(status_code=200)
                mock_post.side_effect = [bucket_created, upload_ok]

                delete_ok = MagicMock(status_code=200)
                mock_delete.return_value = delete_ok

                saved_ref = configured.save('doc-supa-1', b'supabase-ciphertext', 'doc.pdf')
                self.assertEqual(saved_ref, 'supabase://securedoc-citizen-vault/documents/doc-supa-1.enc')
                self.assertEqual(configured.retrieve(saved_ref), b'supabase-ciphertext')
                self.assertTrue(configured.delete(saved_ref))

                # Verify private bucket creation and authenticated endpoint usage
                self.assertEqual(mock_post.call_args_list[0].kwargs['json']['public'], False)
                self.assertIn('/object/authenticated/securedoc-citizen-vault/documents/doc-supa-1.enc', mock_get.call_args_list[1].args[0])
                self.assertEqual(mock_delete.call_args.kwargs['json'], {'prefixes': ['documents/doc-supa-1.enc']})

                # Verify legacy service_role JWT includes Authorization: Bearer header
                legacy_headers = configured._headers()
                self.assertEqual(legacy_headers['apikey'], 'ey-service-role-test-key')
                self.assertEqual(legacy_headers['Authorization'], 'Bearer ey-service-role-test-key')

                # Verify new sb_secret_ key omits Authorization header (uses apikey only)
                secret_client = SupabaseStorageService(
                    'https://demo123.supabase.co',
                    'sb_secret_test_key_123',
                    'securedoc-citizen-vault',
                    fallback=local_fallback
                )
                secret_headers = secret_client._headers('application/octet-stream')
                self.assertEqual(secret_headers['apikey'], 'sb_secret_test_key_123')
                self.assertNotIn('Authorization', secret_headers)
                self.assertTrue(Config.is_supabase_storage_configured('https://demo123.supabase.co', 'sb_secret_test_key_123'))

                # 3. Network failure on save falls back gracefully to local disk
                mock_post.side_effect = requests.ConnectionError("Network unreachable")
                fallback_ref = configured.save('doc-supa-fallback', b'fallback-bytes', 'doc.pdf')
                self.assertTrue(Path(fallback_ref).exists())
                self.assertEqual(configured.retrieve(fallback_ref), b'fallback-bytes')

    def test_09_cors_origin_matching_for_vercel(self):
        allowed = ['https://securedoc.vercel.app', 'https://*.vercel.app']
        self.assertEqual(
            _resolve_cors_origin('https://securedoc.vercel.app', allowed),
            'https://securedoc.vercel.app'
        )
        self.assertEqual(
            _resolve_cors_origin('https://securedoc-preview-123.vercel.app', allowed),
            'https://securedoc-preview-123.vercel.app'
        )
        # Reject spoofed domain suffix
        self.assertIsNone(
            _resolve_cors_origin('https://evil.vercel.app.attacker.com', allowed)
        )
        # Reject unapproved origin when restricted
        self.assertIsNone(
            _resolve_cors_origin('https://untrusted.example.com', allowed)
        )

        # Verify live Flask OPTIONS preflight with restricted CORS_ORIGINS
        prev_origins = self.app.config.get('CORS_ORIGINS')
        try:
            self.app.config['CORS_ORIGINS'] = allowed
            res = self.client.options(
                '/api/health',
                headers={'Origin': 'https://securedoc-git-main.vercel.app'}
            )
            self.assertIn(res.status_code, (200, 204))
            self.assertEqual(res.headers.get('Access-Control-Allow-Origin'), 'https://securedoc-git-main.vercel.app')
            self.assertEqual(res.headers.get('Access-Control-Allow-Credentials'), 'true')
            self.assertIn('Content-Disposition', res.headers.get('Access-Control-Expose-Headers', ''))

            blocked = self.client.options(
                '/api/health',
                headers={'Origin': 'https://untrusted.example.com'}
            )
            self.assertIsNone(blocked.headers.get('Access-Control-Allow-Origin'))
        finally:
            self.app.config['CORS_ORIGINS'] = prev_origins

if __name__ == '__main__':
    unittest.main()
