#!/usr/bin/env bash
# Deploys/updates the issue #652 full-fidelity requests backup Lambda.
#
# Not run or tested anywhere in this work -- no AWS access was available.
# It follows the same shape as this repo's other Lambda deploy scripts
# (e.g. data-engineering/scripts/deploy/deploy_requests_backup.sh from a
# different #652 submission) closely enough to review side by side, but
# every value below needs confirming against the team's actual AWS setup
# before it's run for real.
set -euo pipefail

FUNCTION_NAME="${FUNCTION_NAME:-DE_RequestsFullFidelityBackup}"
REGION="${REGION:-us-east-1}"
RUNTIME="${RUNTIME:-python3.12}"
HANDLER="lambda_function.lambda_handler"
SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../src/requests_backup_export" && pwd)"
BUILD_DIR="$(mktemp -d)"
ZIP_PATH="${BUILD_DIR}/requests_backup_export.zip"

echo "Building deployment package from ${SRC_DIR}"
pip install -r "${SRC_DIR}/requirements.txt" -t "${BUILD_DIR}/package" --quiet
cp "${SRC_DIR}/lambda_function.py" "${BUILD_DIR}/package/"
(cd "${BUILD_DIR}/package" && zip -r -q "${ZIP_PATH}" .)

if aws lambda get-function --function-name "${FUNCTION_NAME}" --region "${REGION}" >/dev/null 2>&1; then
    echo "Updating existing function ${FUNCTION_NAME}"
    aws lambda update-function-code \
        --function-name "${FUNCTION_NAME}" \
        --zip-file "fileb://${ZIP_PATH}" \
        --region "${REGION}"
else
    echo "Creating function ${FUNCTION_NAME}"
    echo "NOTE: --role must be filled in with an execution role that can read the DB SSM parameter and write to the backup bucket; none is set here."
    aws lambda create-function \
        --function-name "${FUNCTION_NAME}" \
        --runtime "${RUNTIME}" \
        --handler "${HANDLER}" \
        --role "REPLACE_WITH_EXECUTION_ROLE_ARN" \
        --zip-file "fileb://${ZIP_PATH}" \
        --timeout 300 \
        --memory-size 512 \
        --region "${REGION}"
fi

rm -rf "${BUILD_DIR}"
echo "Done. Before relying on this in prod:"
echo "  1. Run data-engineering/infrastructure/db/requests_backup_export/001_requests_backup_export.sql against the real DB."
echo "  2. Populate archive.requests_backup_config with the real backup bucket/region/prefix/KMS key."
echo "  3. Confirm the public.requests vs. virginia_dev_saayam_rdbms schema question in lambda_function.py's header comment."
echo "  4. Invoke once manually and check archive.requests_backup_runs before scheduling it."
