# CI/CD, GitOps and Infrastructure Practices

The rules the ai-devops skill applies, with the reason for each. `check_devops.py` enforces the ones marked **(checked)**.

## Contents

1. Delivery model
2. GitHub Actions
3. Supply chain
4. Container image and Helm chart
5. Argo CD
6. Terraform on AWS
7. Local environment
8. Post-deployment testing
9. Mapping the plan to delivery files
10. Review checklist

## 1. Delivery model

```
PR ──► ci (affected projects, unit tests on 3 OSes, offline tests, secret scan, audit, itest, devops lint) ─► merge
main ─► image (build once, scan, SBOM, provenance, sign, push sha tag) ─► PR "deploy(dev): app sha" ─► merge
Argo CD (dev) syncs ─► notification ─► deployed (e2e from VPC runner) ─► promote (test) PR ─► ... ─► prod PR
                                                                       release manager presses Sync in prod
terraform PR ─► fmt, validate, tflint, trivy, plan per env ─► merge ─► apply dev ─► test ─► pre-prod ─► prod (each approved)
```

- **Build once, promote the same artifact.** The image is built only on `main`, tagged with the commit SHA (immutable in ECR), and every environment runs that tag. Promotion copies a tag that already passed the previous environment; nothing is rebuilt.
- **Git is the deployment API.** CI never holds cluster credentials and never runs `kubectl` or `helm upgrade` (SC-39). A deployment is a reviewed change to `deploy/<env>/apps/<app>/values.yaml`; Argo CD applies it and reverts drift.
- **Gates where risk is.** dev and test sync automatically; pre-prod needs CODEOWNERS (release managers) on the promotion PR; prod additionally needs a manual Sync. Terraform applies run in GitHub environments with required reviewers.

## 2. GitHub Actions

| Rule | Why |
|------|-----|
| Top-level `permissions: contents: read`; grant `id-token: write`, `issues: write` … per job **(checked)** | `GITHUB_TOKEN` defaults can be broad; a compromised step should not be able to push code. |
| Every third-party action pinned to a full commit SHA with the version as a comment **(checked)**; `pin_actions.py` pins and refreshes them | Tags are mutable: a hijacked tag (as happened to `trivy-action` in 2026) runs attacker code with your secrets. Dependabot updates SHA pins and their comments. |
| `concurrency` on every workflow **(checked)**: cancel superseded PR runs; never cancel deploys, applies or promotions | Saves runners on PRs; avoids half-applied infrastructure. |
| `timeout-minutes` on every job **(checked)** | A hung job otherwise burns 6 hours of runner time. |
| `actions/checkout` with `persist-credentials: false` **(checked)** | Later steps (and anything they download) cannot reuse the token from `.git/config`. |
| No `pull_request_target` **(checked)**; no untrusted `${{ github.event.* }}`, `inputs.*`, `client_payload` or `head_ref` inside `run:` **(checked)**: pass them through `env:` and validate | Script injection: a branch name or dispatch payload becomes shell code. `repository_dispatch` payloads are validated against a regex before use. |
| AWS through OIDC (`aws-actions/configure-aws-credentials` with `role-to-assume`); each role trusts one repository and an exact `sub` (branch, `pull_request`, or `environment:<env>`) | No long-lived AWS keys in GitHub; a PR cannot assume the apply role. |
| GitHub App token (`actions/create-github-app-token`, `permission-contents: write`, `permission-pull-requests: write`) to open promotion PRs | PRs created with `GITHUB_TOKEN` do not trigger CI, so branch protection would never see a green check. |
| One required status check (`ci-ok`) that fails on any `failure`/`cancelled` in `needs` and passes on `skipped` | Affected-only jobs are skipped often; required checks on individual jobs would block those PRs forever. |
| Affected-project detection (`affected_projects.py`): app → app + its QE suites; lib → transitive dependents; root build files → everything | Mono-repo CI time stays proportional to the change. |
| Composite action `setup-toolchain` (Java 21, uv with cache keyed on `uv.lock`, Gradle with `cache-read-only` off `main`) | One place to change versions; PR builds read but never poison the cache. |
| `actionlint` (with self-hosted labels in `.github/actionlint.yaml`) in CI | Catches expression and schema errors before they run. |
| Self-hosted runners only for jobs that must reach private endpoints (post-deployment tests), labelled `vpc-<env>`, ephemeral, in the environment's VPC | The API is internal-only (SC-15); hosted runners cannot reach it. Never run PR code on them. |

## 3. Supply chain

- Dependencies locked with hashes (`uv.lock`); `pip-audit --strict --require-hashes` on `uv export` output; Dependabot for `uv`, `github-actions`, `docker`, `docker-compose`, `terraform`, `gradle`, grouped, with a 7-day **cooldown** so brand-new releases age before adoption (SC-29).
- Secret scanning: gitleaks over the full history in CI (container pinned to a version), plus pre-commit locally (SC-10).
- Image: BuildKit `provenance: mode=max` and `sbom: true`, an SPDX SBOM artifact (`anchore/sbom-action`), Trivy image scan failing on fixable CRITICAL/HIGH, `cosign sign` by digest with keyless GitHub OIDC identity.
- IaC and manifests: Trivy `config` scan (Terraform, Helm, Dockerfiles) and tflint with the AWS ruleset.

## 4. Container image and Helm chart

The chart implements the service runtime contract (monorepo-conventions.md §6) **(checked on the rendered output for every environment)**:

- Pod: `runAsNonRoot`, UID/GID 10001, `seccompProfile: RuntimeDefault`, `automountServiceAccountToken: false`; container: `readOnlyRootFilesystem`, `allowPrivilegeEscalation: false`, `capabilities.drop: [ALL]`, `/tmp` as a size-limited `emptyDir`. These pass Pod Security Standard *restricted*, which Argo CD enforces on the namespace.
- Probes on `/health` (startup, readiness, liveness), `preStop` sleep so the ALB deregisters before SIGTERM, `terminationGracePeriodSeconds` ≥ the app's 25 s drain.
- Requests on CPU and memory, a memory limit, no CPU limit (throttling hurts latency more than it protects neighbours); HPA on CPU; PDB `minAvailable: 1`; zone topology spread.
- Default-deny NetworkPolicy plus explicit allows (ALB subnets in, DNS, 443 out, database subnets) (SC-38).
- Internal ALB Ingress only (`scheme: internal`, TLS 1.2+ policy, deletion protection).
- Secrets from Secrets Manager through the Secrets Store CSI driver with Pod Identity (`usePodIdentity: "true"`), synced to a Kubernetes Secret for environment variables; never in values files.
- `image.tag` must be a git SHA or digest: the chart `fail`s on empty or `latest` tags, so a broken promotion cannot render.
- Optional CronJob (batch) shares the same security context; `concurrencyPolicy: Forbid`.

## 5. Argo CD

- **App-of-apps + ApplicationSet per environment.** `bootstrap/<env>.yaml` (applied once by a human through SSO) points at `clusters/<env>/`, which holds the AppProjects, the `workloads` ApplicationSet, the `addons` ApplicationSet and Argo CD itself. Adding an app is adding `deploy/<env>/apps/<app>/values.yaml`: the git **files** generator creates the Application **(checked)**.
- **Sync policy:** automated with `prune` and `selfHeal` in dev/test/pre-prod; **prod has no `automated` block** **(checked)**; `ServerSideApply`, `PruneLast`, `CreateNamespace` with `managedNamespaceMetadata` setting Pod Security *restricted* labels; retry with backoff. The prod ApplicationSet uses `applicationsSync: create-update` and `preserveResourcesOnDeletion`, so deleting a values file never deletes prod.
- **Projects, not `default`** **(checked)**: `workloads` allows only this repository and one namespace per app, no cluster-scoped kinds except Namespace, and no RBAC objects; `platform` allows the pinned upstream chart repositories. Never `sourceRepos: ['*']` **(checked)**.
- **Self-managed Argo CD** from pinned chart values (`install/`), with SSO (OIDC), `policy.default: role:readonly`, `exec.enabled: false`, `admin.enabled: false`, group-based RBAC (platform admins; deployers per environment).
- **Notifications → GitHub:** on synced+healthy, a webhook sends `repository_dispatch` (`argocd-app-deployed`, payload app/env/revision) that starts post-deployment tests; on degraded, `argocd-app-degraded` opens an incident issue. The token lives in `argocd-notifications-secret`, sourced from Secrets Manager.
- Add-ons (AWS Load Balancer Controller, Secrets Store CSI driver + AWS provider, metrics-server, Cluster Autoscaler) are Applications from pinned chart versions; their IAM comes from Pod Identity associations in Terraform.

## 6. Terraform on AWS

- **Layout:** small single-purpose modules; one `stacks/platform` composition used by every environment; thin roots in `deploy/<env>/terraform` that only set values. Environments differ in `terraform.tfvars`, never in code.
- **State:** S3 backend with `use_lockfile = true` (native S3 locking, no DynamoDB) and `encrypt = true` **(checked)**; one state bucket per account from `bootstrap/` (versioned, KMS, TLS-only, `prevent_destroy`).
- **Pinning:** `required_version`, provider constraints `~> 6.0` **(checked)** and the committed `.terraform.lock.hcl` **(checked)**; CI inits with `-lockfile=readonly`. Modules are local or pinned by `?ref=`/`version` **(checked)**.
- **Safety rails:** `allowed_account_ids` on the provider **(checked)**; `default_tags`; no literal secrets **(checked)** (RDS uses `manage_master_user_password`; Secrets Manager secrets are created empty and filled out of band); no public EKS endpoint and no `0.0.0.0/0` ingress **(checked)**.
- **Pipeline:** PR → fmt, validate, tflint, Trivy, plan per environment with a read-only role, plan in the job summary; `main` → plan + apply per environment in order, each in a GitHub environment with reviewers, one at a time (`concurrency` per environment, never cancelled).
- **Baseline built here:** VPC across ≥ 2 AZs (app, database, public-for-NAT, firewall subnets), Network Firewall domain allow-list for egress (SC-28), gateway and interface VPC endpoints, flow logs; EKS with private endpoint, access entries (API mode, no creator admin), KMS envelope encryption, all control-plane logs, Bottlerocket managed nodes with IMDSv2 hop limit 1, VPC CNI network policy, Pod Identity agent, CloudWatch observability add-on; ECR immutable + scan on push + KMS + replication to the production account; S3 with SSE-KMS, versioning, Object Lock, lifecycle and TLS-only policy; RDS encrypted with forced TLS, IAM auth, PITR; per-app Pod Identity roles scoped to bucket prefixes and named secrets; CloudTrail (multi-region, validation, Object Lock) with alarms on IAM changes, secret access and log tampering; per-app LLM alarms (API_ERROR rate, daily spend) from structured logs; GitHub OIDC roles `ecr-push` (main), `tf-plan` (PR + main), `tf-apply` (environment).

## 7. Local environment

`deploy/local/compose.yaml` runs the real image with the production runtime contract (read-only, non-root, no capabilities) plus WireMock (Claude stub mapping), LocalStack (S3, Secrets Manager; init script creates the same bucket and secret names) and Postgres, bound to `127.0.0.1` only. `.env.example` holds safe defaults; `.env` is git-ignored. Integration tests do not use this stack; they start their own containers with Testcontainers.

## 8. Post-deployment testing

`deployed.yml` runs `qe/e2e/<app>` (every non-prod environment) and `qe/nft/<app>` (pre-prod) from the environment's VPC runner with `QE_REQUIRE_TARGET=1`, so a missing target fails instead of skipping. `qe-nightly.yml` runs every itest suite and the test-environment e2e/nft nightly. `qe-ab.yml` runs experiments on demand in the `eval` environment with the budget-capped evaluation key (SC-30). Unit tests also run with the network removed (`offline-unit` job, `sudo unshare --net`) to prove offline rule tests (FR-TEST-03).

Secrets and variables the workflows expect:

| Where | Name | Used by |
|-------|------|---------|
| environment `build` | `vars.AWS_ROLE_ECR_PUSH`, `vars.AWS_REGION` | image |
| repository | `vars.PROMOTION_APP_CLIENT_ID`, `secrets.PROMOTION_APP_PRIVATE_KEY` | image, promote |
| repository | `vars.AWS_TF_PLAN_ROLES` (JSON env → role ARN), `vars.AWS_REGION` | terraform plan |
| environment `<env>` | `vars.AWS_ROLE_TF_APPLY` (+ required reviewers) | terraform apply |
| environment `<env>-qe` | `vars.BASE_URL`, `secrets.QE_API_KEY` | deployed, qe-nightly |
| environment `eval` | `secrets.ANTHROPIC_EVAL_API_KEY`, `vars.AB_DATASET_URI` | qe-ab |

## 9. Mapping the plan to delivery files

Read `work-items.json`: every task whose `components` include `infra` or `ci` must appear in an `# Implements:` line of a delivery file **(checked)**, or be waived in `deploy/waivers/<use-case>.yaml` with a reason and an owner (for example a governance sign-off or a drill done by people). Typical mapping:

| Plan task kind | Delivery files |
|----------------|----------------|
| CI pipeline, lint/test matrix, secret scan, audit | `.github/workflows/ci.yml`, `actions/setup-toolchain`, `dependabot.yml` |
| Contract tests / spec validation in CI | `ci.yml` (`openapi` job; contract tests run in `deployed.yml`) |
| Offline test suite with network blocked | `ci.yml` (`offline-unit`) |
| AWS baseline, egress allow-list, secrets, storage, database, observability | `deploy/terraform/modules/*`, `stacks/platform`, env roots |
| Image, chart, deploy with probes/HPA/PDB, CronJob | app `Dockerfile`, `deploy/charts/<app>`, env values, `image.yml`, `promote.yml` |
| Cluster add-ons, Argo CD bootstrap, workload hardening | `deploy/argocd/**`, chart security context and NetworkPolicy |
| Restore drill, load test, security tabletop | infrastructure that enables them (PITR, versioning, `deployed.yml` nft); the exercise itself is a waiver owned by a person |

## 10. Review checklist

- [ ] `check_devops.py --use-case <app> --run-tools` reports all checks passing; `deploy/TRACEABILITY-<app>.md` regenerated.
- [ ] `pin_actions.py .github --check` passes; new actions were pinned with the script, not by hand.
- [ ] `helm template` renders for every environment; `terraform validate` passes for every root; `actionlint` is clean.
- [ ] No placeholder left where a real value is required at deploy time without a `TODO(platform)` marker; the reply lists every placeholder (account IDs, certificate ARNs, DNS names, SSO issuer, GitHub App, runner labels).
- [ ] Nothing in the change gives CI cluster credentials, widens an IAM role beyond its prefixes, or makes an endpoint public.
