-- ============================================================================
-- SecureDoc – Complete All-in-One Supabase.com Setup Script
-- Paste and run this entire script in:
--   Supabase Dashboard -> SQL Editor -> New query
-- ============================================================================

-- 1. USERS TABLE
CREATE TABLE IF NOT EXISTS public.users (
    id VARCHAR(36) PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(20) NOT NULL DEFAULT 'citizen' CHECK (role IN ('citizen', 'admin')),
    phone VARCHAR(20),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_user_email ON public.users (email);
CREATE INDEX IF NOT EXISTS idx_user_role ON public.users (role);

CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_users_updated_at ON public.users;
CREATE TRIGGER trg_users_updated_at
BEFORE UPDATE ON public.users
FOR EACH ROW
EXECUTE FUNCTION public.set_updated_at();

-- 2. DOCUMENTS TABLE
CREATE TABLE IF NOT EXISTS public.documents (
    id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    document_name VARCHAR(255) NOT NULL,
    document_type VARCHAR(100) NOT NULL CHECK (
        document_type IN (
            'Identity Proof',
            'Address Proof',
            'Educational Certificates',
            'Income Certificate',
            'Other Supporting Documents'
        )
    ),
    original_filename VARCHAR(255) NOT NULL,
    file_size BIGINT NOT NULL,
    mime_type VARCHAR(100) NOT NULL,
    storage_reference VARCHAR(500) NOT NULL,
    encryption_algorithm VARCHAR(50) NOT NULL DEFAULT 'AES-256-GCM',
    file_hash_sha256 VARCHAR(64) NOT NULL,
    verification_status VARCHAR(20) NOT NULL DEFAULT 'PENDING' CHECK (
        verification_status IN ('PENDING', 'VERIFIED', 'REJECTED')
    ),
    rejection_reason TEXT NULL,
    upload_timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    verification_start_time TIMESTAMPTZ NULL,
    verification_completion_time TIMESTAMPTZ NULL,
    verification_duration_seconds INTEGER NULL,
    verified_by VARCHAR(36) NULL REFERENCES public.users(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_doc_user ON public.documents (user_id);
CREATE INDEX IF NOT EXISTS idx_doc_status ON public.documents (verification_status);
CREATE INDEX IF NOT EXISTS idx_doc_type ON public.documents (document_type);

-- 3. ACCESS_REQUESTS TABLE
CREATE TABLE IF NOT EXISTS public.access_requests (
    id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    document_id VARCHAR(36) NOT NULL REFERENCES public.documents(id) ON DELETE CASCADE,
    reason TEXT NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'Pending' CHECK (
        status IN ('Pending', 'Approved', 'Rejected')
    ),
    admin_notes TEXT NULL,
    request_date TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    reviewed_at TIMESTAMPTZ NULL,
    reviewed_by VARCHAR(36) NULL REFERENCES public.users(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_access_user ON public.access_requests (user_id);
CREATE INDEX IF NOT EXISTS idx_access_doc ON public.access_requests (document_id);
CREATE INDEX IF NOT EXISTS idx_access_status ON public.access_requests (status);

-- 4. NOTIFICATIONS TABLE
CREATE TABLE IF NOT EXISTS public.notifications (
    id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    title VARCHAR(255) NOT NULL,
    message TEXT NOT NULL,
    type VARCHAR(20) NOT NULL DEFAULT 'info' CHECK (
        type IN ('info', 'success', 'warning', 'danger')
    ),
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    related_document_id VARCHAR(36) NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_notif_user ON public.notifications (user_id);
CREATE INDEX IF NOT EXISTS idx_notif_read ON public.notifications (is_read);

-- 5. AUDIT_LOGS TABLE
CREATE TABLE IF NOT EXISTS public.audit_logs (
    id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NULL REFERENCES public.users(id) ON DELETE SET NULL,
    action VARCHAR(100) NOT NULL,
    resource_type VARCHAR(50) NOT NULL,
    resource_id VARCHAR(100) NULL,
    details TEXT NULL,
    ip_address VARCHAR(45) NULL,
    user_agent VARCHAR(255) NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_audit_user ON public.audit_logs (user_id);
CREATE INDEX IF NOT EXISTS idx_audit_action ON public.audit_logs (action);
CREATE INDEX IF NOT EXISTS idx_audit_created ON public.audit_logs (created_at);

-- 6. ENABLE ROW LEVEL SECURITY (Secures tables from public PostgREST anon access)
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.access_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.notifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_logs ENABLE ROW LEVEL SECURITY;

-- 7. CREATE PRIVATE SUPABASE STORAGE BUCKET FOR ENCRYPTED .enc DOCUMENTS
INSERT INTO storage.buckets (id, name, public, file_size_limit)
VALUES (
    'securedoc-citizen-vault',
    'securedoc-citizen-vault',
    FALSE,
    20971520 -- 20 MB limit (gives headroom above 15 MB plaintext + AES-256-GCM overhead)
)
ON CONFLICT (id) DO NOTHING;

-- 8. SEED DEFAULT DEMO ACCOUNTS (Admin@123456 & Citizen@123456)
INSERT INTO public.users (id, name, email, password_hash, role, phone, is_active)
VALUES
(
    'usr-admin-001',
    'System Administrator',
    'admin@securedoc.gov',
    '$2b$12$jm2mCr6UMcSkTokpMNXf1uoJsl27mb/fhGvn.zhM01q4dvhi1cOpG',
    'admin',
    '+18005550199',
    TRUE
),
(
    'usr-citizen-001',
    'Rahul Sharma',
    'citizen@example.com',
    '$2b$12$CQpby54LdUbJHszprrXEb.r0mLWGdJhPe726GtOtHJ3v5LkYcQPzy',
    'citizen',
    '+919876543210',
    TRUE
),
(
    'usr-citizen-002',
    'Priya Patel',
    'priya.patel@example.com',
    '$2b$12$CQpby54LdUbJHszprrXEb.r0mLWGdJhPe726GtOtHJ3v5LkYcQPzy',
    'citizen',
    '+919812345678',
    TRUE
)
ON CONFLICT (id) DO NOTHING;

INSERT INTO public.audit_logs (id, user_id, action, resource_type, resource_id, details, ip_address, user_agent)
VALUES
(
    'audit-init-001',
    'usr-admin-001',
    'SYSTEM_INITIALIZATION',
    'SYSTEM',
    'supabase_postgres',
    'Supabase PostgreSQL schema and storage bucket initialized successfully.',
    '127.0.0.1',
    'Supabase SQL Editor'
)
ON CONFLICT (id) DO NOTHING;
