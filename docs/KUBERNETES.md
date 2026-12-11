# Optional local Kubernetes deployment (Minikube)

> **Status:** Optional demonstration. Manifests are written and validated with
> `kubectl kustomize`, but no cluster was created or used during development.
> No paid managed cluster is required.

## Why only one replica?

SQLite stores data in a single file on a `ReadWriteOnce` volume. A second pod on
another node could not safely share it. Horizontal scaling requires a networked
database (for example PostgreSQL), session affinity and a different data layer.
The manifest therefore sets `replicas: 1` and `strategy: Recreate`.

## Files

| File | Purpose |
|------|---------|
| `k8s/namespace.yaml` | Isolates resources in the `cloudtaskops` namespace. |
| `k8s/configmap.yaml` | Non-sensitive environment configuration. |
| `k8s/secret.yaml.example` | Template for `SECRET_KEY` and `API_KEY` — copy and edit; never commit real values. |
| `k8s/pvc.yaml` | 1 GiB `ReadWriteOnce` claim for `/app/instance`. |
| `k8s/deployment.yaml` | One replica, probes, resource limits, security context, volumes. |
| `k8s/service.yaml` | `ClusterIP` service on port 80 → container port 8000. |
| `k8s/kustomization.yaml` | Applies all files together with common labels and namespace. |

## Prerequisites

```bash
minikube start --driver=docker        # Apple Silicon: docker driver works well
kubectl config current-context        # should show minikube
```

## Step 1 — make the image available to Minikube

```bash
cd /Users/bikashmandal/cloudtaskops
docker build -t cloudtaskops:local .
minikube image load cloudtaskops:local
```

Alternative: `eval $(minikube docker-env)` then build (the image goes straight
into Minikube's daemon).

## Step 2 — create the optional secret

```bash
cp k8s/secret.yaml.example k8s/secret.yaml
# Edit k8s/secret.yaml with real random values, then:
kubectl apply -f k8s/secret.yaml
```

`secret.yaml` is git-ignored. The Deployment marks the secret as `optional`, so
the app still starts without it (using the development default key) for a local
demo.

## Step 3 — deploy

```bash
kubectl apply -k k8s/
kubectl get all -n cloudtaskops
kubectl get pvc -n cloudtaskops
```

## Step 4 — inspect and test

```bash
kubectl get pods -n cloudtaskops -w
kubectl describe pod -n cloudtaskops -l app=cloudtaskops
kubectl logs -n cloudtaskops -l app=cloudtaskops --tail=100
kubectl port-forward -n cloudtaskops svc/cloudtaskops 8080:80
curl -i http://127.0.0.1:8080/health
curl -i http://127.0.0.1:8080/ready
```

Inside the cluster you can also run a temporary debug pod:

```bash
kubectl run -it --rm debug --image=curlimages/curl --restart=Never -- \
  curl http://cloudtaskops.cloudtaskops.svc.cluster.local/health
```

## Step 5 — remove everything

```bash
kubectl delete -k k8s/
minikube stop          # optional
```

## Security context explained

- Pod level: `runAsNonRoot: true`, `runAsUser: 1000`, `fsGroup: 1000`.
- Container level: `allowPrivilegeEscalation: false`, `readOnlyRootFilesystem: true`,
  all Linux capabilities dropped.
- The writable SQLite directory is a mounted PVC; `/tmp` is an `emptyDir`.
- Resource requests (100m CPU / 128Mi) and limits (500m CPU / 512Mi) prevent
  one pod from starving the node.
- Probes: a startup probe allows a slow first boot, then readiness (`/ready`)
  and liveness (`/health`) take over.
