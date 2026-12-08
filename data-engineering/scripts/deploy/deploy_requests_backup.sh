#!/usr/bin/env bash
# Package and deploy DE_ArchiveRequestsBackup.
# Creates no IAM, no bucket, and no database objects.
# Apply src/requests_backup_export/sql/001_archive_bookkeeping.sql first.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
SRC="$ROOT/src/requests_backup_export"
FN_NAME="${FN_NAME:-DE_ArchiveRequestsBackup}"
BUCKET="${BUCKET:-saayam-virginia-archive}"
STREAM="${STREAM:-backup}"
STATE_STORE="${STATE_STORE:-postgres}"
REGION="${AWS_REGION:-us-east-1}"
RUNTIME="${RUNTIME:-python3.11}"
ROLE_ARN="${ROLE_ARN:?set ROLE_ARN to the Lambda execution role}"

work="$(mktemp -d)"
cleanup() { rm -rf "$work"; }
trap cleanup EXIT

cp -R "$SRC"/. "$work/"
python3 -m pip install -q -r "$SRC/requirements.txt" -t "$work"
(cd "$work" && zip -qr /tmp/requests_backup_export.zip .)

ENV_VARS="Variables={BUCKET=$BUCKET,STREAM=$STREAM,STATE_STORE=$STATE_STORE,S3_PREFIX=backup,COMPRESS=gzip}"
if [[ "${INLINE_DB_CREDS:-0}" == "1" ]]; then
  PARAM="${DB_PARAM:?set DB_PARAM when INLINE_DB_CREDS=1}"
  CREDS="$(aws ssm get-parameter --name "$PARAM" --with-decryption --query Parameter.Value --output text)"
  # EVALUATION ONLY: plaintext in the function configuration.
  ENV_VARS="Variables={BUCKET=$BUCKET,STREAM=$STREAM,STATE_STORE=$STATE_STORE,S3_PREFIX=backup,COMPRESS=gzip,DB_CONFIG_JSON=$(printf '%s' "$CREDS" | python3 -c 'import json,sys; print(json.dumps(sys.stdin.read()))')}"
fi

cmd="${1:-deploy}"
case "$cmd" in
  deploy)
    if aws lambda get-function --function-name "$FN_NAME" --region "$REGION" >/dev/null 2>&1; then
      aws lambda update-function-code --function-name "$FN_NAME" --zip-file fileb:///tmp/requests_backup_export.zip --region "$REGION" >/dev/null
      aws lambda update-function-configuration --function-name "$FN_NAME" --environment "$ENV_VARS" --region "$REGION" >/dev/null
    else
      aws lambda create-function \
        --function-name "$FN_NAME" \
        --runtime "$RUNTIME" \
        --role "$ROLE_ARN" \
        --handler lambda_function.lambda_handler \
        --timeout 300 \
        --memory-size 512 \
        --zip-file fileb:///tmp/requests_backup_export.zip \
        --environment "$ENV_VARS" \
        --region "$REGION" >/dev/null
    fi
    echo "deployed $FN_NAME"
    ;;
  invoke)
    aws lambda invoke --function-name "$FN_NAME" --payload '{"triggered_by":"manual"}' --cli-binary-format raw-in-base64-out /tmp/requests_backup_invoke.json --region "$REGION"
    cat /tmp/requests_backup_invoke.json; echo
    ;;
  logs)
    aws logs tail "/aws/lambda/$FN_NAME" --since 1h --region "$REGION"
    ;;
  *)
    echo "usage: $0 [deploy|invoke|logs]" >&2
    exit 2
    ;;
esac
