"""Container/hosting entrypoint for the judge-accessible FleetMedic demo.

Starts the FastAPI app on the port the platform provides, seeds a fresh
synthetic database, and turns on demo mode. Everything here is simulated: no
AWS calls, no customer data, no credentials.

Env overrides:
  PORT                      listen port (default 8000)
  FLEETMEDIC_DB             sqlite path (default /tmp/fleetmedic-demo.db)
  FLEETMEDIC_DEMO_MODE      defaults to 1 here
  FLEETMEDIC_RUNTIME_ARN    if set, the real AgentCore diagnosis path is used
                            instead of the demo rule engine
"""
import os

os.environ.setdefault("FLEETMEDIC_DB", "/tmp/fleetmedic-demo.db")
os.environ.setdefault("FLEETMEDIC_DEMO_MODE", "1")
# Reset is safe ONLY because DEMO_MODE guarantees synthetic data and the seed
# runs once at boot; it lets a judge restart the walkthrough at any time.
os.environ.setdefault("FLEETMEDIC_ALLOW_RESET", "1")

import uvicorn  # noqa: E402

from engine.core import Store  # noqa: E402

db = os.environ["FLEETMEDIC_DB"]
Store(db).seed()  # one synthetic tenant-a/tenant-b dataset per boot

if __name__ == "__main__":
    uvicorn.run(
        "engine.api:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000")),
        proxy_headers=True,
        forwarded_allow_ips="*",
        log_level="info",
    )
