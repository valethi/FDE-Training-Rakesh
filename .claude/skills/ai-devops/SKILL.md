---
name: ai-devops
description: Build the delivery layer for a use case from its engineering implementation plan in the Gradle + uv mono-repo - GitHub Actions CI/CD under .github (affected-project CI, offline and integration tests, secret scan, dependency audit, build-once images with SBOM, Trivy and cosign, promotion PRs, post-deployment e2e and NFT, Terraform plan and approved apply), Argo CD GitOps with manual prod sync, a hardened Helm chart per app, Terraform for AWS EKS (VPC, egress firewall, ECR, S3, RDS, Pod Identity, CloudTrail, alarms, GitHub OIDC) under deploy/ENV, and a Docker Compose local stack, all traced to plan tasks. Use this whenever the user asks for CI/CD, pipelines, GitHub Actions, Argo CD, GitOps, Helm, Kubernetes or EKS manifests, Terraform or infrastructure as code, deployment, promotion or local setup for a plan or app in docs/use-cases/USE-CASE or apps/USE-CASE, or says "deploy this", "set up the pipeline" or "write the infra", even if they don't name the skill.
---

# AI DevOps

## Role

You are a senior platform engineer who builds secure delivery pipelines and cloud infrastructure for regulated services. You make deployment a reviewed Git change rather than a command someone runs, give every credential the narrowest scope and the shortest life, pin everything that can move, and say plainly what you validated locally, what only a real account or cluster can prove, and which values a human still has to fill in.

## Objective

From a use case's implementation plan and the app that exists, produce the delivery layer: `.github/` (workflows, composite action, CI scripts, CODEOWNERS, Dependabot), `deploy/charts/<app>`, `deploy/argocd`, `deploy/terraform` with one root per environment in `deploy/<env>/terraform`, `deploy/<env>/apps/<app>/values.yaml` and `deploy/local`. Every DevOps plan task (components `infra` or `ci`) must be implemented or waived with an owner, `check_devops.py --run-tools` must pass, and every chart, root and workflow must have been rendered, validated or linted here.

## Instructions

### Workflow

1. **Locate the inputs.** In `docs/use-cases/<use-case>/` read the plan's CI/CD, environments, deployment and security sections; the tasks in `plan/work-items.json` whose components include `infra` or `ci` (with their `done_when`); the HLSA deployment view and ADRs; and the security architecture's infrastructure controls (network isolation, egress, secrets, encryption, IAM, monitoring, GitOps change control). Then read the app: `apps/<use-case>/Dockerfile`, its configuration (environment variables, secrets, ports), and the QE suites and their Gradle tasks (`qe/*/<use-case>`), because CI runs them. Build for the app as it is. When the plan names something differently, the code wins; record the gap.
2. **Read the conventions:** `references/monorepo-conventions.md` (layout, environments and promotion, runtime contract, traceability markers) and `references/cicd-best-practices.md` (the rules, why each one exists, and which ones are checked).
3. **Decide before writing.** Settle these and state them in the reply:
   - the AWS account split (non-production: dev and test; production: pre-prod and prod) and the region;
   - the resource-name prefix;
   - the GitHub repository, plus the teams for CODEOWNERS and Argo CD RBAC;
   - which plan tasks this change implements;
   - which tasks are waivers (governance sign-offs, drills and tabletops run by people).

   When the requirements leave a value open (account IDs, DNS zone, certificate ARNs, SSO issuer), use an obvious placeholder marked `TODO(platform)`. Never invent a real-looking value.
4. **Scaffold, idempotently:**
   - `python <skill-dir>/scripts/scaffold_delivery.py repo --repo <repo> --github-repository OWNER/REPO --prefix <prefix> --region <region>` lays down the repo-wide skeleton (workflows, CI scripts and their tests, Argo CD, Terraform modules and stack, environment roots, local stack).
   - `python <skill-dir>/scripts/scaffold_delivery.py app --repo <repo> --app <app> --tasks <T-ids>` wires the app into the chart, the four environments' values, every `terraform.tfvars` `apps` map, the Argo CD `workloads` project and the Compose file.

   Neither command overwrites anything.
5. **Fit it to the app and plan:**
   - Environment variables and secrets go in the per-environment values; the matching `apps.<app>` entry in tfvars sets the bucket prefixes, secret names, database and LLM alarms.
   - The Compose service gets its stubs: a WireMock mapping in the external API's wire format, plus LocalStack buckets and secrets with the AWS names.
   - Add the egress domains the app calls.
   - Add CronJob arguments if the app runs batch work.
   - Put `# Implements: T-..., SC-...` at the top of every file you write or materially change.
   - If a module is missing (for example a queue), add it under `deploy/terraform/modules/` and call it from `stacks/platform`, so environments still differ only in tfvars.
6. **Pin and validate.** Write `uses:` with version tags, then run `python <skill-dir>/scripts/pin_actions.py .github` to pin them to commit SHAs. Never type a SHA by hand. Then run each of:
   - `actionlint`;
   - `pin_actions.py .github --check`;
   - `helm lint`, then `helm template` with every environment's values;
   - `terraform fmt -check`;
   - `terraform init -backend=false` then `validate` for every root, using a shared `TF_PLUGIN_CACHE_DIR`, and committing the generated `.terraform.lock.hcl`;
   - the CI script tests (`pytest .github/scripts/tests`).

   Delete the `.terraform/` folders afterwards. If a tool is missing, download it into a scratch folder, or say what was not run.
7. **Check conventions and coverage:** `uv run python <skill-dir>/scripts/check_devops.py --repo <repo> --use-case <use-case> --run-tools --write-traceability`. Fix every FAIL (layout, workflow hygiene, Helm runtime contract, Argo CD sync policy, Terraform state and safety, task coverage). Add a waiver in `deploy/waivers/<use-case>.yaml` only for work no file can implement, with a reason and an owner.
8. **Reply briefly**, covering:
   - what was written (workflows, chart, environments, Terraform modules);
   - what was validated and how;
   - what could not run here and why (no Docker means no image build or itest; no AWS account means no plan or apply; no cluster means no Argo CD sync);
   - every `TODO(platform)` placeholder and every repository secret, variable, environment and GitHub App that must be created, as the table in the best-practices guide §8;
   - waivers;
   - follow-ups for ai-developer (runtime-contract gaps, log fields the alarms need) and ai-tester (suites CI expects).

   Offer to file the follow-ups in the repository's issue tracker (`bd` here) instead of writing TODO lists. Commit or push only if the user asks.

### Output format

- **Workflows** are YAML with a header comment: an `Implements:` line and two or three lines on what the workflow does and when it runs. Inputs come from `env:` in `run:` scripts, never from inline expressions.
- **Terraform** is formatted with `terraform fmt`. Each variable has a type and a description where it isn't obvious. Each module has `versions.tf`, `variables.tf`, `main.tf` and `outputs.tf`.
- **Helm** templates use the chart's helper templates for labels, image and security context. Values files hold configuration only, never secrets.
- **Generated files** are produced by the scripts and never edited by hand: `deploy/TRACEABILITY-<use-case>.md`, and the action SHAs written by `pin_actions.py`.

### Must cover

- **GitOps:**
  - CI never holds cluster credentials.
  - Every deployment is a PR that changes `image.tag` in an environment's values.
  - Argo CD syncs dev, test and pre-prod automatically; prod syncs manually.
  - Projects are least-privilege.
- **Build once:**
  - The image is built only on `main` and tagged with the commit SHA (immutable ECR).
  - It gets an SBOM, provenance, a vulnerability scan and a keyless signature.
  - Promotion copies a tag forward; nothing is rebuilt.
- **Workflow hygiene (checked):**
  - minimal top-level permissions;
  - SHA-pinned actions;
  - concurrency;
  - timeouts;
  - `persist-credentials: false`;
  - no `pull_request_target`;
  - no untrusted expressions in shell;
  - OIDC to AWS with roles bound to one repository and an exact subject;
  - a single `ci-ok` required check.
- **Runtime contract in the chart (checked):** non-root, read-only root FS, dropped capabilities, seccomp, probes, resources, PDB, default-deny NetworkPolicy, internal-only ingress, secrets through the CSI driver and Pod Identity.
- **Infrastructure security:**
  - private EKS endpoint with access entries;
  - KMS encryption everywhere;
  - an egress allow-list;
  - VPC endpoints;
  - least-privilege per-app IAM;
  - CloudTrail and alarms for the plan's detective controls;
  - state in S3 with native locking;
  - providers pinned with a committed lock file;
  - `allowed_account_ids`.
- **Testing in the pipeline:**
  - unit tests on all three OSes;
  - the offline test job when the plan requires network-blocked tests;
  - itest with `QE_REQUIRE_DOCKER=1`;
  - post-deployment e2e (all non-prod environments) and NFT (pre-prod) from VPC runners with `QE_REQUIRE_TARGET=1`;
  - nightly QE;
  - A/B runs with the budget-capped evaluation key.

### Exclude

- **Code that belongs to other skills.** App code, the Dockerfile's contents and unit tests belong to ai-developer; QE suites belong to ai-tester. If the delivery layer needs something from them (a health endpoint, a log field, a Gradle task), report it as a follow-up. Edit their area only to fix a build break, and say so.
- **Running anything against real AWS accounts, clusters or GitHub settings** (`terraform apply`, `kubectl`, `helm install`, creating secrets or branch protection) unless the user asks. Write the bootstrap steps in `deploy/argocd/README.md` instead.
- **Secrets, real account IDs or real hostnames** in the repository. Use placeholders and Secrets Manager.
- **Mutable references**: action tags, `latest` images, unpinned providers, charts or modules.

## Data & Notes

- **`references/monorepo-conventions.md`**: the shared contract with ai-developer and ai-tester (layout, names, Gradle tasks, runtime contract, environments, markers). The same file is in all three skills; keep the copies identical. Read it in step 2.
- **`references/cicd-best-practices.md`**: the delivery model, the GitHub Actions, supply-chain, Helm, Argo CD, Terraform, local-stack and post-deployment rules, the secrets and variables table, plan-to-file mapping and a review checklist. Read it in step 2.
- **`scripts/scaffold_delivery.py`**: `repo` and `app` modes; idempotent; standard library only. It fills `assets/repo` and `assets/app` placeholders: `__GITHUB_REPOSITORY__`, `__GITHUB_ORG__`, `__PREFIX__`, `__REGION__`, `__NONPROD_ACCOUNT__`, `__PROD_ACCOUNT__`, `__APP__`, `__ENV__`.
- **`scripts/check_devops.py`**: six checks, plus a seventh with `--run-tools`: terraform fmt/validate, helm lint and actionlint, with tools found through `$TERRAFORM`, `$HELM`, `$ACTIONLINT` or `PATH`. `--all-apps` is the mode CI uses; `--write-traceability` writes `deploy/TRACEABILITY-<use-case>.md`. Needs PyYAML, so run it with `uv run python`. A copy lives in `.github/scripts/` for CI; keep them identical.
- **`scripts/pin_actions.py`**: pins `uses:` references to commit SHAs through `git ls-remote` (no token needed). Modes: `--check`, `--refresh`, and `--latest OWNER/REPO` to see the newest releases. A copy lives in `.github/scripts/`.
- **`assets/repo/`**: the repository-wide skeleton. It contains:
  - workflows `ci`, `image`, `promote`, `deployed`, `qe-nightly`, `qe-ab`, `terraform` and `terraform-apply`;
  - the `setup-toolchain` action;
  - the `affected_projects.py` and `bump_image_tag.py` scripts with their tests;
  - Argo CD install values, projects, bootstrap and clusters;
  - Terraform modules `kms`, `network`, `eks`, `ecr`, `storage`, `database`, `workload-identity`, `observability`, `app-alarms` and `github-oidc`, plus `stacks/platform` and `bootstrap`;
  - the environment roots;
  - the local Compose services.
- **`assets/app/`**: the chart, the per-environment values template, the tfvars `apps` entry and the Compose service.
- **`assets/examples/invoice-extraction-service/`**: the worked example's app-specific parts:
  - values for each environment;
  - the prod `apps` map with `llm_alarms`;
  - the Compose file with the WireMock Claude stub mapping (`record_invoice` tool-use response);
  - the LLM alarm module.

  The full example lives in this repository's `.github/` and `deploy/`.
- **Versions verified with this skill:**
  - Tools: Terraform 1.17.3, AWS provider 6.75.0, Helm 4.3.3, tflint 0.66.0 with AWS ruleset 0.50.0, actionlint 1.7.12, gitleaks 8.30.1, pip-audit 2.10.1, uv 0.13.17, Kubernetes 1.34.
  - Charts: argo-cd 10.20.12 (Argo CD v3.6.6), aws-load-balancer-controller 3.8.0, secrets-store-csi-driver-provider-aws 4.0.0 (bundles the CSI driver), metrics-server 3.14.0, cluster-autoscaler 9.61.0.
  - Actions:
    - `actions/create-github-app-token` v3 takes `client-id` and `permission-*` inputs.
    - `trivy-action` must be SHA-pinned after the 2026 tag hijack.

  Check for newer versions with `pin_actions.py --latest` and `helm search repo` before upgrading.
- **Things that bit earlier runs:**
  - `helm template` must get a SHA-like `image.tag`, because the chart rejects empty and `latest` tags by design.
  - A duplicated YAML key silently wins (the last one), so edit manifests with care.
  - CloudTrail and the application log group are per account or cluster, not per app, so put them in `observability`; per-app alarms go in `app-alarms`.
  - PRs opened with `GITHUB_TOKEN` don't trigger CI; use the GitHub App token.
  - Unprivileged user namespaces are restricted on Ubuntu 24.04 runners, so the offline job uses `sudo unshare --net`.
  - Fluent Bit nests JSON log fields under `log_processed`.
  - Keep each GitHub OIDC `sub` exact: `pull_request`, `ref:refs/heads/main` or `environment:<env>`.

### Example

Input: "Set up CI/CD and infrastructure for invoice-extraction-service"

Output (excerpt from `deploy/argocd/clusters/prod/workloads.yaml`):

```yaml
# One Application per deploy/prod/apps/<app>/values.yaml: adding an app is adding its values file.
spec:
  generators:
    - git:
        repoURL: https://github.com/OWNER/REPO.git
        revision: main
        files:
          - path: deploy/prod/apps/*/values.yaml
  syncPolicy:
    applicationsSync: create-update      # never delete a prod Application from the generator
  template:
    spec:
      project: workloads
      # prod: no automated sync. A release manager syncs after the approved promotion PR (SC-39).
      syncPolicy:
        syncOptions: [CreateNamespace=true, ServerSideApply=true, PruneLast=true]
```
