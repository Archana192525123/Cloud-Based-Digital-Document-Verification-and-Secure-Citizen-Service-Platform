import os
import sys
from pathlib import Path

# Add backend directory to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app import create_app
from seed_data import seed

app = create_app()

if __name__ == '__main__':
    # Auto-seed sample users and documents if running directly
    try:
        seed()
    except Exception as e:
        print(f"[WARN] Auto-seed note: {e}")

    port = int(os.getenv('PORT', '5000'))
    default_host = '0.0.0.0' if os.getenv('RENDER') else '127.0.0.1'
    host = os.getenv('HOST', default_host)
    debug = os.getenv('FLASK_DEBUG', 'False').lower() in ('true', '1')

    print("\n" + "=" * 70)
    print("  SECUREDOC - DIGITAL DOCUMENT VERIFICATION PORTAL")
    print("  Cloud-Based Digital Document Verification & Secure Citizen Service")
    print("=" * 70)
    print(f"  * Server running at: http://{host}:{port}/")
    print(f"  * REST API Base:     http://{host}:{port}/api")
    print(f"  * Health check:      http://{host}:{port}/api/health")
    print("=" * 70)
    print("  DEMONSTRATION CREDENTIALS:")
    print("  - Administrator: admin@securedoc.gov   / Admin@123456")
    print("  - Citizen:       citizen@example.com   / Citizen@123456")
    print("=" * 70 + "\n")

    app.run(host=host, port=port, debug=debug)
