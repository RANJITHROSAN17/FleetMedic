# Hosted judge design: security & delivery gates

Status: experimental, unvalidated, no deployment approval or public URL.

## Trust boundaries
1. Browser → API: HTTPS and JWT verification must be performed before the Lambda. JWT issuer/audience must be fixed to the intended Cognito pool/client. Test invalid/expired/wrong-audience tokens and direct function invocation attempts.
2. API → Lambda: only API Gateway should have resource-policy permission to invoke; account IAM can still grant direct access, so audit principals and permissions. Lambda assumes claims are genuine and cannot validate event provenance by itself.
3. Lambda → Runtime: narrow identity policy to the correct Runtime and endpoint resources, verify invocation behavior against AWS docs, no wildcard write roles. Session IDs are randomly generated; isolation alone is not tenant authorization.
4. Synthetic demo → storage: no data from real customers. No tenant or role selections accepted from client. Future storage must bind every read/write to a server-authorized workspace identity; future approvals require distinct verified users and transactional, replay-safe exact-action authorization.

## Required before deployment
- Design judge account provisioning, password rotation, recovery, identity and authorization; share credentials privately, not in public project fields.
- Create complete frontend, synthetic workflow, persistent judge session state, audit & reset isolation; model output never authorizes actions.
- Implement controls for usage/cost, quotas and endpoint abuse. Budget alarms are not spend caps; throttle and reserved concurrency also do not enforce dollar limits. Define response to alarms and manual disable procedure.
- Validate SAM template with tooling and AWS documentation; inspect generated IAM and Lambda resource policy. Reduce permissions and verify endpoint authorization. Avoid seeding accounts by asserting emails are verified without verifying ownership.
- Integration and negative tests: invalid/expired/wrong-audience token, direct invocation, no/cross-tenant access, replay, altered action, stale approval, abuse, failure handling, model timeout, reset isolation, correct receipt; test from an independent browser.
- Pricing estimate including Cognito, API Gateway, Lambda, AgentCore, Bedrock, logs, network, storage and tax; account for credit expiry on Dec 31 and availability through Jan 22. Review service limits, actual credit expiry and terms. Set alerts and document monitoring; obtain separate explicit approval before deployment.
- Final documentation must describe what is actually deployed and tested, not just this proposal.

## Local template iteration
The draft now proposes a Cognito hosted OAuth code-flow client and configurable callback origin; it does not create or mark any judge account as verified. The hosted domain, ownership and HTTPS origin must be established. Still absent: a same-origin frontend and routing layer, actual manually provisioned users and secure invitation delivery, independent browser/login test, complete account reset, credential lifecycle, and test of API Gateway JWT handling for the exact Cognito token and audience. This change has not been validated by SAM or deployed. Existing AWS Runtime dependency security update remains undeployed.
