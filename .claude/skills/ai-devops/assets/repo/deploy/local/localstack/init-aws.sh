#!/usr/bin/env bash
# Runs inside LocalStack when it is ready: buckets and secrets with the same names as in AWS.
set -euo pipefail
for bucket in ${LOCAL_BUCKETS:-}; do
  awslocal s3api create-bucket --bucket "$bucket" --create-bucket-configuration LocationConstraint=__REGION__
  awslocal s3api put-bucket-versioning --bucket "$bucket" --versioning-configuration Status=Enabled
done
for secret in ${LOCAL_SECRETS:-}; do
  awslocal secretsmanager create-secret --name "$secret" --secret-string "local-only"
done
echo "local AWS ready"
