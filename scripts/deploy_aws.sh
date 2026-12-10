#!/usr/bin/env bash
# FleetMedic — one-command deploy to AWS App Runner with a REAL Bedrock model.
#
#   ./scripts/deploy_aws.sh --dry-run     # print every action, change nothing
#   ./scripts/deploy_aws.sh               # actually deploy
#
# Creates, in your account:
#   1. IAM role for App Runner to pull the image        (ECR read only)
#   2. IAM role the app runs as, able to call ONE model (least privilege)
#   3. ECR repository
#   4. Builds the Dockerfile and pushes the image
#   5. App Runner service, public HTTPS URL, no stored secrets
#
# Prerequisites: AWS CLI v2 logged in (`aws sts get-caller-identity` works),
# Docker running, and Bedrock model access enabled for the model in REGION.
#
# Cost warning: App Runner bills hourly while running. It is not free tier.
# Use `./scripts/deploy_aws.sh --teardown` when finished to stop the charges.
set -euo pipefail

SERVICE="${FLEETMEDIC_SERVICE:-fleetmedic-demo}"
MODEL="${FLEETMEDIC_BEDROCK_MODEL:-amazon.nova-lite-v1:0}"
REGION="${AWS_REGION:-ap-southeast-2}"
REPO_NAME="${SERVICE}"
IMAGE_TAG="${IMAGE_TAG:-latest}"
MAX_PER_CLIENT="${FLEETMEDIC_MAX_MODEL_CALLS_PER_CLIENT:-5}"
MAX_PER_DAY="${FLEETMEDIC_MAX_MODEL_CALLS_PER_DAY:-300}"

say()  { printf '\033[1;36m%s\033[0m\n' "$*"; }
ok()   { printf '\033[1;32m  ✓ %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m  ! %s\033[0m\n' "$*"; }
die()  { printf '\033[1;31mERROR: %s\033[0m\n' "$*"; exit 1; }

DRY=0
TEARDOWN=0
for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY=1 ;;
    --teardown) TEARDOWN=1 ;;
    -h|--help) sed -n '2,20p' "$0"; exit 0 ;;
    *) die "unknown argument: $arg" ;;
  esac
done

run() {
  if [ "$DRY" = "1" ]; then
    printf '  [dry-run] %s\n' "$*"
  else
    "$@"
  fi
}

awsq() { aws --region "$REGION" "$@"; }

# ---------------------------------------------------------------- preflight
say "Preflight"
command -v aws >/dev/null || die "AWS CLI not found. Install AWS CLI v2: https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html"
command -v docker >/dev/null || die "Docker not found (needed to build the image)."
ok "aws CLI and docker present"

ACCOUNT="$(aws sts get-caller-identity --query Account --output text 2>/dev/null || true)"
[ -n "$ACCOUNT" ] && [ "$ACCOUNT" != "None" ] || die "Not authenticated. Run: aws configure  (or export AWS_PROFILE=...)"
ok "account ...${ACCOUNT: -4}, region $REGION"

if [ "$TEARDOWN" = "1" ]; then
  say "Teardown: removing App Runner service and ECR repository"
  ARN="$(awsq apprunner list-services --query "ServiceSummaryList[?ServiceName=='$SERVICE'].ServiceArn" --output text 2>/dev/null || true)"
  if [ -n "$ARN" ] && [ "$ARN" != "None" ]; then
    run awsq apprunner delete-service --service-arn "$ARN"
    ok "App Runner service deleted (stops billing)"
  else
    warn "no App Runner service named $SERVICE"
  fi
  run awsq ecr delete-repository --repository-name "$REPO_NAME" --force
  ok "ECR repository deleted"
  say "IAM roles are left in place (harmless). Remove manually if you wish:"
  echo "  aws iam delete-role --role-name ${SERVICE}-instance"
  echo "  aws iam delete-role --role-name ${SERVICE}-ecr"
  exit 0
fi

# ------------------------------------------------------------------- IAM
say "IAM roles"
TRUST_APP='{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"tasks.apprunner.amazonaws.com"},"Action":"sts:AssumeRole"}]}'
TRUST_BUILD='{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"build.apprunner.amazonaws.com"},"Action":"sts:AssumeRole"}]}'
INSTANCE_ROLE="${SERVICE}-instance"
ECR_ROLE="${SERVICE}-ecr"

if [ "$DRY" = "1" ]; then
  echo "  [dry-run] create IAM role $INSTANCE_ROLE (Bedrock-only policy)"
  echo "  [dry-run] create IAM role $ECR_ROLE (ECR read only)"
else
  if aws iam get-role --role-name "$INSTANCE_ROLE" >/dev/null 2>&1; then
    warn "role $INSTANCE_ROLE already exists, reusing"
  else
    aws iam create-role --role-name "$INSTANCE_ROLE" \
      --assume-role-policy-document "$TRUST_APP" \
      --description "FleetMedic demo runtime: Bedrock invoke only" >/dev/null
    ok "created $INSTANCE_ROLE"
  fi

  # Least privilege: one model, one runtime. Mirrors infra/instance-role-policy.json.
  POLICY=$(cat <<JSON
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ConverseWithOnlyTheDiagnosisModel",
      "Effect": "Allow",
      "Action": ["bedrock:InvokeModel"],
      "Resource": ["arn:aws:bedrock:${REGION}::foundation-model/${MODEL}"]
    },
    {
      "Sid": "InvokeOnlyTheFleetMedicRuntime",
      "Effect": "Allow",
      "Action": ["bedrock-agentcore:InvokeAgentRuntime"],
      "Resource": [
        "arn:aws:bedrock-agentcore:${REGION}:${ACCOUNT}:runtime/FleetMedic-*",
        "arn:aws:bedrock-agentcore:${REGION}:${ACCOUNT}:runtime/FleetMedic-*/runtime-endpoint/*"
      ]
    },
    {
      "Sid": "DenyWriteActionsThatCouldCostOrLeak",
      "Effect": "Deny",
      "Action": ["s3:*", "ec2:*", "iam:*", "organizations:*", "bedrock:CreateModelCustomizationJob"],
      "Resource": "*"
    }
  ]
}
JSON
)
  aws iam put-role-policy --role-name "$INSTANCE_ROLE" \
    --policy-name "${SERVICE}-bedrock-only" --policy-document "$POLICY" >/dev/null
  ok "attached Bedrock-only inline policy to $INSTANCE_ROLE"

  if aws iam get-role --role-name "$ECR_ROLE" >/dev/null 2>&1; then
    warn "role $ECR_ROLE already exists, reusing"
  else
    aws iam create-role --role-name "$ECR_ROLE" \
      --assume-role-policy-document "$TRUST_BUILD" \
      --description "App Runner image pull" >/dev/null
    aws iam attach-role-policy --role-name "$ECR_ROLE" \
      --policy-arn arn:aws:iam::aws:policy/service-role/AWSAppRunnerServicePolicyForECRAccess
    ok "created $ECR_ROLE (ECR read only)"
  fi
fi

INSTANCE_ROLE_ARN="arn:aws:iam::${ACCOUNT}:role/${INSTANCE_ROLE}"
ECR_ROLE_ARN="arn:aws:iam::${ACCOUNT}:role/${ECR_ROLE}"

# -------------------------------------------------------------------- ECR
say "ECR repository"
if [ "$DRY" = "1" ]; then
  echo "  [dry-run] create ecr repository $REPO_NAME"
else
  if awsq ecr describe-repositories --repository-names "$REPO_NAME" >/dev/null 2>&1; then
    warn "repository $REPO_NAME exists"
  else
    awsq ecr create-repository --repository-name "$REPO_NAME" \
      --image-scanning-configuration scanOnPush=true >/dev/null
    ok "created repository $REPO_NAME"
  fi
fi

REGISTRY="${ACCOUNT}.dkr.ecr.${REGION}.amazonaws.com"
IMAGE_URI="${REGISTRY}/${REPO_NAME}:${IMAGE_TAG}"

say "Build and push image → $IMAGE_URI"
if [ "$DRY" = "1" ]; then
  echo "  [dry-run] docker build -t $IMAGE_URI ."
  echo "  [dry-run] docker push $IMAGE_URI"
else
  awsq ecr get-login-password | docker login --username AWS --password-stdin "$REGISTRY" >/dev/null
  ok "docker logged in to ECR"
  docker build -t "$IMAGE_URI" . >/dev/null
  ok "image built"
  docker push "$IMAGE_URI" >/dev/null
  ok "image pushed"
fi

# --------------------------------------------------------------- App Runner
say "App Runner service"
SOURCE=$(cat <<JSON
{
  "ImageRepository": {
    "ImageIdentifier": "${IMAGE_URI}",
    "ImageRepositoryType": "ECR",
    "ImageConfiguration": {
      "Port": "8000",
      "RuntimeEnvironmentVariables": {
        "FLEETMEDIC_DEMO_MODE": "1",
        "FLEETMEDIC_ALLOW_RESET": "1",
        "FLEETMEDIC_BEDROCK_MODEL": "${MODEL}",
        "AWS_REGION": "${REGION}",
        "FLEETMEDIC_MAX_MODEL_CALLS_PER_CLIENT": "${MAX_PER_CLIENT}",
        "FLEETMEDIC_MAX_MODEL_CALLS_PER_DAY": "${MAX_PER_DAY}"
      }
    }
  },
  "AutoDeploymentsEnabled": false,
  "AuthenticationConfiguration": { "AccessRoleArn": "${ECR_ROLE_ARN}" }
}
JSON
)

if [ "$DRY" = "1" ]; then
  echo "  [dry-run] apprunner create-service --service-name $SERVICE"
  echo "  [dry-run]   source: $IMAGE_URI"
  echo "  [dry-run]   instance role: $INSTANCE_ROLE_ARN"
  echo "  [dry-run]   env: FLEETMEDIC_BEDROCK_MODEL=$MODEL"
  echo
  say "Dry run complete. Nothing was created. Re-run without --dry-run to deploy."
  exit 0
fi

# Wait for the IAM role to be assumable by App Runner.
sleep 12

EXISTING="$(awsq apprunner list-services --query "ServiceSummaryList[?ServiceName=='$SERVICE'].ServiceArn" --output text)"
if [ -n "$EXISTING" ] && [ "$EXISTING" != "None" ]; then
  warn "service exists, updating (new image will deploy)"
  awsq apprunner update-service --service-arn "$EXISTING" --source-configuration "$SOURCE" >/dev/null
  SERVICE_ARN="$EXISTING"
else
  SERVICE_ARN="$(awsq apprunner create-service \
    --service-name "$SERVICE" \
    --source-configuration "$SOURCE" \
    --instance-configuration "{\"Cpu\":\"1024\",\"Memory\":\"2048\",\"InstanceRoleArn\":\"${INSTANCE_ROLE_ARN}\"}" \
    --health-check-configuration '{"Protocol":"HTTP","Path":"/health","Interval":10,"Timeout":5,"HealthyThreshold":1,"UnhealthyThreshold":5}' \
    --query 'Service.ServiceArn' --output text)"
  ok "created service"
fi

say "Waiting for the service to become RUNNING (usually 3-5 minutes) ..."
URL=""
for i in $(seq 1 60); do
  read -r STATUS SVCURL <<<"$(awsq apprunner describe-service --service-arn "$SERVICE_ARN" \
      --query 'Service.[Status,ServiceUrl]' --output text)"
  echo "  [$i/60] $STATUS"
  case "$STATUS" in
    RUNNING) URL="https://${SVCURL}"; break ;;
    CREATE_FAILED|DELETE_FAILED) die "service failed to start. Inspect: aws apprunner describe-service --service-arn $SERVICE_ARN" ;;
  esac
  sleep 15
done

[ -n "$URL" ] || die "timed out waiting for RUNNING; check the console"

say "Deployed: $URL"

say "Verifying the REAL model path is active"
for i in $(seq 1 12); do
  HEALTH="$(curl -fsS "$URL/health" 2>/dev/null || true)"
  if [ -n "$HEALTH" ]; then break; fi
  sleep 10
done
echo "  /health -> ${HEALTH:-<no response>}"

case "$HEALTH" in
  *'"diagnosis_mode":"bedrock"'*|*'"diagnosis_mode": "bedrock"'*)
      ok "diagnosis_mode=bedrock — real Amazon Bedrock is live" ;;
  *"demo-rules"*)
      warn "still in demo mode: Bedrock is unreachable from the instance role."
      warn "Most likely the model is not enabled in $REGION. Enable it in the Bedrock"
      warn "console (Model access), then: ./scripts/deploy_aws.sh   (to redeploy)" ;;
  *)
      warn "could not confirm diagnosis_mode; open $URL/health manually" ;;
esac

cat <<EOF

$(printf '\033[1;32m%s\033[0m' "Next (submission):")
  1. Judges test here:            $URL
  2. Capture real-AWS evidence:   python scripts/verify_aws.py   (with FLEETMEDIC_BEDROCK_MODEL set)
  3. Put that URL in the Devpost "Deployed URL" field.

$(printf '\033[1;33m%s\033[0m' "Billing reminder:")
  App Runner charges hourly while running. When judging finishes, stop it:
      ./scripts/deploy_aws.sh --teardown
EOF
