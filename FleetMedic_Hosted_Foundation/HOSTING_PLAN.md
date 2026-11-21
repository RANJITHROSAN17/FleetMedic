# FleetMedic hosted judge demo — integration and release plan

## Status
Design in progress. No hosted URL exists. `template.yaml` is experimental and does not create the website, connect same-origin browser routes, provision judges, or demonstrate end-to-end authentication. Do not deploy it as a finished solution. The local authorizer assumptions have not been tested on AWS. A previous SAM lint pass confirmed template structure only, before subsequent changes.

## Proposed deployment topology
- A private S3 bucket for static browser assets, served publicly via CloudFront with origin access control (S3 bucket public access blocked).
- CloudFront routes `/api/*` to the regional API Gateway HTTP API and removes `/api` before forwarding; all other requests go to the static website. The JWT Authorization header must reach API Gateway; caching must be disabled for `/api/*`. Carefully validate CloudFront routing, Host behavior, forwarding and CORS with deployed tests before use.
- API Gateway validates Cognito user-pool tokens before invoking Lambda. Only route-specific invocation permissions should be granted. API invocation authorization and Lambda resource policy must be reviewed; the Lambda handler cannot authenticate a forged direct-invocation event.
- The Lambda reads/writes only its DynamoDB state table using a key derived server-side from the verified JWT subject; it may invoke only the configured existing Runtime and endpoint. Confirm exact AWS IAM resources for AgentCore endpoint access and enforce account/region conditions. Store and workflow tests use fakes; they do not establish AWS tenant isolation.
- The browser uses OAuth authorization code flow with PKCE. Cognito-hosted login must have correct HTTPS callback, token expiry, logout, audience and issuer validation. Browser config contains only public identifiers. No AWS credentials or private client secret in static files.

## Critical implementation gaps
1. There is no CloudFront/S3 deployment implementation, static asset upload mechanism, secure same-origin router or browser `config.json` provisioning yet. Existing config.example.json uses placeholders only.
2. Cognito domain/client provisioning and invitation/recovery of authorized judge users need review. No user should be marked verified without correct validation. Independent judge accounts should be issued securely; no credentials on public pages.
3. Same-user acknowledgement is not independent approval. It is explicitly labeled a simulated acknowledgement, not separation of duties. Synthetic data only; no AWS remediation. The second-tenant health check from the local demo is not implemented in this hosted prototype.
4. A per-subject, conditional reset has been added and fake-client tested, including deletion of expired records. Test concurrent requests, authorization and asynchronous TTL behavior on AWS before inviting judges.
5. AgentCore requests can exceed HTTP API integration timeouts. Research timeout limits, design asynchronous polling or graceful timeout, and test with actual Runtime latencies. Avoid uncontrolled retries that incur extra cost.
6. Add tests for forged/direct Lambda invocations, real identity tokens, expired/wrong-audience tokens, cross-user state, concurrent updates, rate limits, session expiration, logging redaction, real runtime failure handling and browser flow. Review prompt injection and limits.
7. Review correct Cognito token type, OAuth logout, login CSRF/PKCE, response headers/content security policy, S3 security, CloudFront behavior, IAM role policies, API throttling and abuse controls. SAM lint is not a security test. Implement quotas/disable procedure and billing alarms; none ensures a dollar cap.
8. Assess dependency security updates separately: changed lockfile on main has not been deployed to the existing Runtime and has only local checks.

## Cost and operational plan required before deployment
Estimate CloudFront requests/data, S3 storage/requests, API Gateway, Lambda invocations, DynamoDB, Cognito, CloudWatch logs, AgentCore runtime CPU/session duration and Bedrock tokens. Check free-tier terms and credit eligibility. Reserve money for usage after promotional credit expiry. User authorized a $20 planning limit for after expiry, not an automatic hard cap. Set billing alarms and an operational stop procedure. Obtain explicit approval of expected deployment changes and costs before running SAM deploy, creating users or publishing.

## Definition of done
A judge receives a URL and secure login, opens the browser from an independent device, creates a synthetic incident, invokes real AgentCore diagnosis, reviews and acknowledges the simulated action, executes and verifies synthetic recovery, views a receipt, and repeats safely. Document limitations, test failures, and costs. The app stays available free to judges through Jan 22, 2027, 5 p.m. Pacific. Update architecture, HLD, repo README and video to match the demonstrated build.

## Experimental website template added
`website-draft.yaml` is an unvalidated, standalone CloudFormation draft for a private S3 origin, CloudFront origin access control and same-origin API route rewrite. It has not been deployed, and does not finish the system. Validate all CloudFront configuration, JWT header forwarding, origin Host behavior, the S3 bucket policy, asset/config upload and cost; test against real endpoints before use. Cognito callback requires the actual CloudFront URL, creating a bootstrapping dependency that needs a reviewed two-stage deployment. PriceClass_100 coverage/latency must be evaluated for Indian users. No CSP/security headers or operations lifecycle are configured. Do not deploy this draft or claim it is secure.

## Additional local changes awaiting verification
A draft per-user 10-diagnosis limit is stored in DynamoDB, but it is not a monetary cap and all failures/retries must be tested. Requests may consume quota even if another job is already running or queuing fails; the limit record is subject to TTL cleanup and can eventually reset. The browser logout now redirects to Cognito and the CloudFront draft has a proposed restrictive response-header policy. Validate CSP against actual Cognito domain, API routing and browser sign-in; the updated website template has not been linted or deployed. These local changes may not be present on the user's GitHub branch yet.
