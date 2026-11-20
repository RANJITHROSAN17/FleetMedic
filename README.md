# FleetMedic — Phase 3 engineering foundation

**Status: local simulator + initial integration scaffold, NOT production-ready.** No public app, no real AWS remediation, no multi-user authentication, no AgentCore Memory/Identity/Gateway wiring, no DevOps Agent integration and no deployed runtime. Do not expose this API publicly. CDK creates only a log group. AgentCore entrypoint and Bedrock integration are implemented but not AWS-tested. SQLite is local single-process storage, not durable multi-tenant cloud infrastructure. The role header is easily spoofed and is intentionally only a local demonstration persona selector.

## Local setup (Windows PowerShell)
From this project's folder:
```powershell
uv venv --python 3.12
.\.venv\Scripts\Activate.ps1
uv pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m scripts.seed
$env:FLEETMEDIC_ALLOW_RESET='1'
uvicorn engine.api:app --host 127.0.0.1 --port 8000
```
Open http://127.0.0.1:8000/docs locally. Reset erases all synthetic state. Never expose the API on the internet; there is no authentication.

### Local flow
Open another PowerShell window:
```powershell
$op=@{'X-Demo-Actor'='a-operator'}
$approver=@{'X-Demo-Actor'='a-approver'}
$i=Invoke-RestMethod -Method Post http://127.0.0.1:8000/incidents -Headers $op
$p=Invoke-RestMethod -Method Post "http://127.0.0.1:8000/incidents/$($i.incident_id)/proposal" -Headers $op
Invoke-RestMethod -Method Post "http://127.0.0.1:8000/proposals/$($p.proposal_id)/approve" -Headers $approver
Invoke-RestMethod -Method Post "http://127.0.0.1:8000/proposals/$($p.proposal_id)/execute" -Headers $op
Invoke-RestMethod -Method Get "http://127.0.0.1:8000/incidents/$($i.incident_id)" -Headers $op
```
The optional `/incidents/{id}/diagnose` endpoint makes an actual Strands Bedrock model call. Set `AWS_PROFILE=fleetmedic`, `AWS_REGION=ap-southeast-2`, and `BEDROCK_MODEL_ID` to a model enabled in the project. Check region, model permissions and cost before testing. Credentials stay in your normal AWS profile; do not commit them. Diagnosis is advisory and is not required or allowed to authorize actions; the present flow uses a fixed deterministic planner.

## AgentCore and infrastructure status
`engine/runtime.py` provides a proposed AgentCore Runtime entrypoint that calls the Strands diagnosis agent; it has not been deployed or checked against your account or SDK versions. It accepts synthetic data only, has no IAM/tenant authentication, and cannot safely host private information. `infra/` contains a CDK foundation skeleton, not the promised platform deployment. Do not deploy until the architecture and cost are reviewed. The `scripts/seed.py` seeds two simulated customers; no customer AWS account roles are used.

## Security limitations and next work
The API uses self-declared headers, local SQLite and a local lock; audit logs are not immutable. Simulator's `healthy` field is deliberately simple and does not establish production recovery. Fixed synthetic evidence and a single runbook do not establish a general incident correlator. There is no autonomous execution and no genuinely independent health telemetry. The implementation enforces approval and separation of duties in local logic, not real-world identity. No verified production ROI, tenant isolation, scale, or resilience claims.

Before any public demo: implement authenticated tenant membership and scoped sessions; hardened server-side authorization; durable conditional state and idempotency; AgentCore Gateway, Identity and Memory integration; protected audit/OTel; reset and abuse controls; rate limiting; reliable verifier; IaC for deployment; security tests. Validate real Frontier Agent integration independently before claiming it. Use a dedicated AWS sandbox, never real customer production accounts.
