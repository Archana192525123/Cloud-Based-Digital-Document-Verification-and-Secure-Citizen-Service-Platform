-- ============================================================================
-- SecureDoc – Sample Seed Data for PostgreSQL / Supabase
-- Default Admin:   admin@securedoc.gov / Admin@123456
-- Default Citizen: citizen@example.com / Citizen@123456
-- Passwords are hashed with bcrypt ($2b$12$...)
-- ============================================================================

-- 1. Insert Default Administrator and Sample Citizens (idempotent)
INSERT INTO public.users (id, name, email, password_hash, role, phone, is_active)
VALUES
(
    'usr-admin-001',
    'System Administrator',
    'admin@securedoc.gov',
    '$2b$12$jm2mCr6UMcSkTokpMNXf1uoJsl27mb/fhGvn.zhM01q4dvhi1cOpG', -- Admin@123456
    'admin',
    '+18005550199',
    TRUE
),
(
    'usr-citizen-001',
    'Rahul Sharma',
    'citizen@example.com',
    '$2b$12$CQpby54LdUbJHszprrXEb.r0mLWGdJhPe726GtOtHJ3v5LkYcQPzy', -- Citizen@123456
    'citizen',
    '+919876543210',
    TRUE
),
(
    'usr-citizen-002',
    'Priya Patel',
    'priya.patel@example.com',
    '$2b$12$CQpby54LdUbJHszprrXEb.r0mLWGdJhPe726GtOtHJ3v5LkYcQPzy', -- Citizen@123456
    'citizen',
    '+919812345678',
    TRUE
)
ON CONFLICT (id) DO NOTHING;

-- 2. Audit log entry for system initialization
INSERT INTO public.audit_logs (id, user_id, action, resource_type, resource_id, details, ip_address, user_agent)
VALUES
(
    'audit-init-001',
    'usr-admin-001',
    'SYSTEM_INITIALIZATION',
    'SYSTEM',
    'supabase_postgres',
    'System database and initial security roles initialized successfully.',
    '127.0.0.1',
    'System Bootstrapper'
)
ON CONFLICT (id) DO NOTHING;
