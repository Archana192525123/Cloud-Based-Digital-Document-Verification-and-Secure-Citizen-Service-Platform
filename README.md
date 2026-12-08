# SecureDoc – Cloud-Based Digital Document Verification and Secure Citizen Service Platform

[![Security: AES-256-GCM](https://img.shields.io/badge/Security-AES--256--GCM-emerald.svg)](#security-architecture)
[![Backend: Python Flask](https://img.shields.io/badge/Backend-Python%20Flask-blue.svg)](#backend-architecture)
[![Database: Supabase PostgreSQL](https://img.shields.io/badge/Database-Supabase%20Postgres%20%7C%20SQLite-emerald.svg)](#database-design)
[![Frontend: React & Tailwind](https://img.shields.io/badge/Frontend-React%20%7C%20TailwindCSS-sky.svg)](#frontend-design)

> **Academic Project Title:** Cloud-Based Digital Document Verification and Secure Citizen Service Platform  
> **Portal Name:** SecureDoc – Digital Document Verification Portal  
> **Tagline:** *"Your Documents. Verified. Secured. Accessible."*

---

## 1. Executive Summary & Objective

**SecureDoc** is an end-to-end, full-stack, enterprise-grade digital citizen portal designed to eliminate paper bureaucracy, prevent document tampering, and streamline the administrative verification lifecycle.

Citizens can upload vital digital credentials (identity proofs, address proofs, academic degrees, income certificates), store them under military-grade **AES-256-GCM authenticated encryption**, track verification durations, and request controlled Identity and Access Management (IAM) permissions. Administrators utilize a real-time governance console with dynamic charts, pending review queues, inspection tools, verification timing calculation, and comprehensive audit logs.

---

## 2. System Architecture & Modules

The platform implements three foundational core modules:

```
+-----------------------------------------------------------------------------------+
|                                 CLIENT LAYER                                      |
|   React 18 SPA | Tailwind CSS | Lucide Icons | Chart.js Dynamic Visualizations   |
+-----------------------------------------------------------------------------------+
                                        |  REST API / JWT Bearer
+-----------------------------------------------------------------------------------+
|                              APPLICATION BACKEND                                  |
|   Python 3.12 Flask REST Engine                                                  |
|   - Auth & RBAC Middleware (Citizen vs Administrator)                             |
|   - Multi-Tier Validator (MIME-Type, File Size, Magic Bytes Header Signature)     |
|   - Verification Duration Clock Engine                                            |
|   - In-App Notification Dispatcher                                                |
|   - System Security Audit Logger                                                  |
+-----------------------------------------------------------------------------------+
             |                                              |
+-----------------------------------+      +----------------------------------------+
|      CRYPTOGRAPHY & STORAGE       |      |          RELATIONAL DATABASE           |
|  - AES-256-GCM Authenticated Enc  |      |  Supabase PostgreSQL / SQLite Fallback |
|  - 96-bit Nonce + 128-bit Auth Tag|      |  - postgres (public schema + RLS)      |
|  - SHA-256 Pre/Post Digest Check  |      |  - users, documents, access_requests   |
|  - Pluggable Vault (Supabase / S3)|      |  - notifications, audit_logs           |
+-----------------------------------+      +----------------------------------------+
```

### Module 1: Document Upload & Authentication
- **User Authentication:** Registration and login with bcrypt work factor 12 hashing and RFC 7519 JWT tokens.
- **Role-Based Access Control (RBAC):** Strict separation of Citizen and Administrator capabilities.
- **Document Categories Supported:**
  1. Identity Proof (Aadhaar, Passport, National ID)
  2. Address Proof (Utility Bill, Rental Agreement)
  3. Educational Certificates (Degree, Marksheet)
  4. Income Certificate (Salary Slip, Tax Assessment)
  5. Other Supporting Documents
- **Multi-Tier File Validation:**
  - Permitted formats: `PDF`, `PNG`, `JPG`, `JPEG` (up to 15 MB).
  - Magic byte inspection: verifies `%PDF-`, `\x89PNG`, `\xff\xd8\xff` to eliminate disguised executables.
  - Automatically marks initial status as **PENDING**.

### Module 2: Document Verification & Secure Storage
- **Verification Workflow:**
  1. Citizen uploads document $\rightarrow$ system computes SHA-256 hash and encrypts payload with AES-256-GCM.
  2. Document appears in Administrator's **Pending Verification Queue**.
  3. Administrator opens review window $\rightarrow$ initiates verification review clock.
  4. Administrator inspects decrypted preview and selects **VERIFIED** or **REJECTED**.
  5. If rejected, a specific rejection reason is mandatory.
  6. Citizen receives instant in-app notification.
  7. Verification duration is recorded in seconds and formatted (e.g. `2m 4s`).
- **Decryption & Authorized Streaming:** Decryption occurs only in memory upon authenticated request by the legitimate owner or administrator.

### Module 3: Service Dashboards & IAM Access Requests
- **Citizen Dashboard:**
  - Dynamic cards: *Total Uploaded*, *Verified Documents*, *Pending Review*, *Rejected Documents*, *Access Requests*.
  - Search and filter by category or status.
  - One-click secure decryption & download.
  - Request IAM access / controlled sharing with formal justification.
- **Administrator Dashboard:**
  - Dynamic cards: *Total Registered Citizens*, *Total Documents*, *Verified Documents*, *Pending Verification*, *Rejected Documents*, *Average Verification Time*.
  - Visual charts powered by Chart.js (Status distribution Doughnut, category distribution).
  - Pending review queue with quick inspection.
  - Citizen management table (activate / deactivate accounts).
  - Access request approval / rejection console.
  - Real-time audit logs viewer.

---

## 3. Technology Stack

| Component | Technology | Role |
| :--- | :--- | :--- |
| **Frontend** | React 18, Tailwind CSS, Lucide Icons, Chart.js | Responsive, government-inspired citizen & admin portal |
| **Backend** | Python 3.12, Flask, SQLAlchemy ORM | RESTful API endpoints, encryption pipeline, business logic |
| **Database** | Supabase PostgreSQL (with zero-config SQLite fallback) | Relational schema (`public` schema with RLS, foreign keys & indexes) |
| **Security** | `cryptography` (AES-256-GCM), `bcrypt`, `pyjwt` | Data at rest encryption, password hashing, authenticated sessions |
| **Storage** | Supabase Storage (private encrypted vault) + Local / S3 Adapter | Encrypted `.enc` blob storage with automatic local fallback |
| **Container** | Docker & Docker Compose | Multi-container orchestration (DB, API, Frontend) |

---

## 4. Default Demonstration Credentials

Pre-seeded demonstration accounts for immediate evaluation:

| Role | Email Address | Password | Permissions |
| :--- | :--- | :--- | :--- |
| **Administrator** | `admin@securedoc.gov` | `Admin@123456` | Review queue, verify/reject, user management, audit logs, IAM approvals |
| **Citizen (Demo 1)** | `citizen@example.com` | `Citizen@123456` | Upload, view status, download decrypted docs, request access |
| **Citizen (Demo 2)** | `priya.patel@example.com` | `Citizen@123456` | Secondary citizen for multi-user testing |

---

## 5. Quick Start Instructions (Windows Laptop)

### Option A: Zero-Config Direct Execution (Recommended)

The platform is engineered to work out of the box on Windows with zero setup hurdles. If Supabase environment variables are not yet set or unreachable, the application **automatically falls back to its integrated local SQLite database and local encrypted vault**, ensuring 100% test reliability!

1. **Open PowerShell or Command Prompt** and navigate to the project directory:
   ```powershell
   cd C:\Users\User\.gemini\antigravity\scratch\securedoc
   ```

2. **Run the Automated Test Suite** to verify all cryptographic and API workflows:
   ```powershell
   python -m unittest discover -s backend\tests -v
   ```
   *(All 6 comprehensive tests will pass in under 2 seconds).*

3. **Start the Platform Server:**
   ```powershell
   python backend\run.py
   ```
   *Or double-click `start_server.bat`.*

4. **Access the Application in your Browser:**
   Open: **[http://127.0.0.1:5000/](http://127.0.0.1:5000/)**
   - Click **"Sign In"** $\rightarrow$ switch between **Citizen Portal** and **Admin Console** tabs.
   - Use the demo credentials above or click **"Register Citizen"** to create a new citizen account.

---

### Option B: Running with Supabase.com (PostgreSQL + Storage)

1. **Create a Project on [supabase.com](https://supabase.com)** and open **SQL Editor → New query**.
2. **Initialize Database Schema, RLS, Private Storage Bucket & Demo Users:**
   Paste and run the contents of [`database/supabase_setup.sql`](database/supabase_setup.sql) in the Supabase SQL Editor.
   *(Or run `database/schema.sql` followed by `database/seed.sql`.)*
3. **Copy Your Connection Details from Supabase Dashboard:**
   - **Database URI:** Click **Connect** (top bar) → **Connection string** → **Transaction pooler** (or **Session pooler**) URI.
   - **Project URL & Secret Key:** Go to **Project Settings → API Keys** → copy **Project URL** (`https://<project-ref>.supabase.co`) and your **Secret key** (`sb_secret_...`, or legacy **service_role** key `eyJ...`) for backend-only use.
4. **Configure `.env` File:**
   ```ini
   DATABASE_URL=postgresql://postgres.<project-ref>:<your-db-password>@aws-0-<region>.pooler.supabase.com:6543/postgres?sslmode=require

   STORAGE_BACKEND=supabase
   SUPABASE_URL=https://<project-ref>.supabase.co
   SUPABASE_SECRET_KEY=<your-sb_secret-key>
   # Or, if using the legacy JWT key:
   # SUPABASE_SERVICE_ROLE_KEY=<your-service-role-jwt>
   SUPABASE_STORAGE_BUCKET=securedoc-citizen-vault
   ```
5. **Launch the Application:**
   ```powershell
   python backend\run.py
   ```
   Verify active backends via `GET /api/health` (`database_backend: "supabase_postgresql"`, `storage_backend: "supabase"`).

---

### Option C: Running with Docker Compose

For containerized cloud deployment testing:

```bash
docker compose up --build
```
- **Frontend Portal:** `http://localhost:3000`
- **Backend REST API:** `http://localhost:5000` (connects to Supabase using `.env`)

---

### Option D: Cloud Deployment (Render Backend + Vercel Frontend + Supabase)

#### 1. Database & Storage on Supabase.com
- Run [`database/supabase_setup.sql`](database/supabase_setup.sql) in Supabase **SQL Editor** to create tables, RLS policies, the private `securedoc-citizen-vault` bucket, and demo accounts.

#### 2. Backend API on Render (`render.yaml`)
1. Push this repository to GitHub (`.env` is gitignored via `.gitignore`).
2. In Render Dashboard, create a **Blueprint** (auto-detects [`render.yaml`](render.yaml)) or a **Web Service**:
   - **Build Command:** `pip install -r backend/requirements.txt`
   - **Start Command:** `python backend/seed_data.py && gunicorn --chdir backend --bind 0.0.0.0:$PORT --workers 1 --threads 4 --timeout 120 run:app`
   - **Health Check Path:** `/api/health`
3. Set Environment Variables on Render:
   - `DATABASE_URL` — Supabase Transaction/Session Pooler Postgres URI (`?sslmode=require`)
   - `SUPABASE_URL` — `https://<project-ref>.supabase.co`
   - `SUPABASE_SECRET_KEY` — your `sb_secret_...` key (or `SUPABASE_SERVICE_ROLE_KEY` if using legacy JWT)
   - `SUPABASE_STORAGE_BUCKET` — `securedoc-citizen-vault`
   - `STORAGE_BACKEND` — `supabase`
   - `ENCRYPTION_KEY` — 32-byte Base64 AES-256 key (generate a fresh production key before storing real files)
   - `CORS_ORIGINS` — `*` initially, then lock down to `https://<your-app>.vercel.app,https://*.vercel.app`

#### 3. Frontend Portal on Vercel (`frontend/vercel.json`)
1. Import the repository in Vercel (recommended **Root Directory:** `frontend`, though root [`vercel.json`](vercel.json) also supports repo root).
2. Add Environment Variable in Vercel:
   - `VITE_API_BASE_URL` — your Render backend URL (e.g., `https://securedoc-api.onrender.com`)
3. Deploy — `npm run build` compiles [`frontend/dist/`](frontend/dist/) and injects `VITE_API_BASE_URL` so browser uploads (up to 15 MB) go directly to your Render backend.

---

## 6. Sample Documents for Testing

Safe test documents have been generated in the `sample_documents/` folder:

1. `sample_documents/sample_id_proof.png` – Mock citizen identity card with digital seal.
2. `sample_documents/sample_address_proof.pdf` – Mock residential utility bill.
3. `sample_documents/sample_certificate.pdf` – Mock academic degree transcript.

**How to test upload:**
1. Sign in as `citizen@example.com` / `Citizen@123456`.
2. Click **"Upload New Document"**.
3. Select Category: *Educational Certificates*.
4. Enter Name: *Bachelor of Technology Degree*.
5. Select `sample_certificate.pdf` and click **"Encrypt & Upload to Vault"**.
6. Sign in as `admin@securedoc.gov` / `Admin@123456`.
7. Notice the document in the **Pending Review Queue**. Click **"Review & Verify"**.
8. Inspect details and click **"Mark as VERIFIED"** or **"Reject Document"** with a reason.
9. Return to the Citizen Dashboard to observe the updated badge, calculated verification duration, and notification!

---

## 7. REST API Endpoints Reference

| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/auth/register` | Public | Register new citizen account |
| `POST` | `/api/auth/login` | Public | Authenticate user & return JWT token |
| `POST` | `/api/auth/logout` | Authenticated | Invalidate session & log audit event |
| `GET` | `/api/auth/me` | Authenticated | Retrieve current user profile |
| `POST` | `/api/documents/upload` | Citizen | Upload, validate & AES-256-GCM encrypt document |
| `GET` | `/api/documents` | Authenticated | List authorized documents (Citizen: own; Admin: all) |
| `GET` | `/api/documents/<id>` | Authenticated | Retrieve document metadata |
| `GET` | `/api/documents/<id>/download`| Authenticated | Decrypt in-memory & stream file payload |
| `GET` | `/api/admin/documents/pending`| Admin | Retrieve pending verification queue |
| `PUT` | `/api/admin/documents/<id>/start-review` | Admin | Start verification timer clock |
| `PUT` | `/api/admin/documents/<id>/verify` | Admin | Approve document, calculate duration, notify |
| `PUT` | `/api/admin/documents/<id>/reject` | Admin | Reject with mandatory reason & notify |
| `POST` | `/api/access-requests` | Citizen | Submit IAM access / sharing request |
| `GET` | `/api/access-requests` | Authenticated | List access requests (Citizen: own; Admin: all) |
| `PUT` | `/api/admin/access-requests/<id>` | Admin | Approve or reject IAM request |
| `GET` | `/api/dashboard/citizen` | Citizen | Dynamic metrics, recent docs & notifications |
| `GET` | `/api/dashboard/admin` | Admin | Dynamic system counts, pending queues & charts |
| `GET` | `/api/admin/users` | Admin | List citizens & document counts |
| `PUT` | `/api/admin/users/<id>/toggle-status` | Admin | Activate / deactivate user account |
| `GET` | `/api/admin/audit-logs` | Admin | Query immutable security audit trail |
| `GET` | `/api/notifications` | Authenticated | Retrieve user's in-app notifications |
| `PUT` | `/api/notifications/read-all` | Authenticated | Mark all notifications as read |
| `GET` | `/api/health` | Public | System status & encryption health check |

---

## 8. Cloud Storage Integration (Supabase Storage / Optional AWS S3)

By default, SecureDoc uses **Supabase Storage** (`STORAGE_BACKEND=supabase`) with a private bucket (`securedoc-citizen-vault`) and automatically falls back to the local disk vault (`backend/uploads/`) when Supabase credentials are not configured or unreachable.

- Files are **encrypted locally with AES-256-GCM before upload** (`documents/<id>.enc`), so Supabase Storage only holds authenticated ciphertext blobs without decryption keys.
- You can optionally switch to AWS S3 (`STORAGE_BACKEND=s3` with `boto3` and `AWS_*` vars) or force local disk storage (`STORAGE_BACKEND=local`).

---

## 9. Security & Academic Integrity Statement

- **Cryptographic Grounding:** The AES-256-GCM scheme utilizes Galois/Counter Mode authenticated encryption with a unique 96-bit nonce per file, safeguarding against replay, truncation, and chosen-ciphertext attacks.
- **Academic Context:** In compliance with the project specification, document verification represents review and validation through the platform's administrative workflow and does not claim legal governmental authority.
