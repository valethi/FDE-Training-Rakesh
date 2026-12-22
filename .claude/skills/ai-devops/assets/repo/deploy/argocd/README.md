# Argo CD

GitOps for every cluster: Argo CD in each environment's EKS cluster syncs from `main` of this repository.

| Path | What |
|------|------|
| `install/values.yaml`, `install/values-<env>.yaml` | Argo CD chart values: SSO, RBAC, `exec` disabled, notifications to GitHub (`repository_dispatch`) |
| `bootstrap/<env>.yaml` | Root Application (app-of-apps) for an environment |
| `clusters/<env>/` | What that cluster runs: projects, the `workloads` ApplicationSet (one app per `deploy/<env>/apps/<app>/values.yaml`), the `addons` ApplicationSet and Argo CD itself |
| `projects/` | `workloads` (this repo only, one namespace per app) and `platform` (pinned upstream charts) |

Sync policy: dev, test and pre-prod sync automatically (prune, self-heal); **prod syncs manually** after the approved promotion PR.

## Bootstrap (once per cluster, by a platform engineer through SSO)

```bash
aws eks update-kubeconfig --name __PREFIX__-<env>        # SSO role with an EKS access entry
helm install argocd argo-cd --repo https://argoproj.github.io/argo-helm --version 10.20.12 \
  -n argocd --create-namespace -f deploy/argocd/install/values.yaml -f deploy/argocd/install/values-<env>.yaml
kubectl apply -f deploy/argocd/bootstrap/<env>.yaml
```

After that, every change (including to Argo CD itself) is a reviewed PR. CI never holds cluster credentials.
