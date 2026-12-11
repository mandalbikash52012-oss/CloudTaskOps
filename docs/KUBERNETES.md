# Local Kubernetes demo (minikube)

> **Status:** Optional demonstration, **actually run locally**. It is not a
> production deployment and no cloud or managed Kubernetes cluster was used.
> Verified on macOS (darwin, arm64) with Docker Engine 29.10.1, minikube v1.39.0
> and kubectl v1.37.3; the minikube cluster reported Kubernetes v1.37.0,
> containerd 2.3.4 and arm64.

This guide explains what each command does and why the check matters, so you can
repeat the demonstration yourself.

## What was actually verified in this session

| Check | Result |
|-------|--------|
| `minikube start --driver=docker --memory=4096 --cpus=2` | Node Ready after 13 s. |
| `docker build -t cloudtaskops:local .` and `minikube image load cloudtaskops:local` | Both succeeded; image about 61.3 MB inside minikube. |
| `kubectl kustomize k8s/` | Rendered 152 lines. |
| `kubectl apply -k k8s/` | Created the namespace, ConfigMap, Service, PVC and Deployment. |
| `kubectl rollout status deployment/cloudtaskops -n cloudtaskops --timeout=180s` | `deployment "cloudtaskops" successfully rolled out`. |
| Pod state | `cloudtaskops-6f788c5c9d-55rjm` was 1/1 Running with 0 restarts. |
| Service | ClusterIP `10.111.148.13:80/TCP`. |
| Port-forward on `18080` | `/health` 200, `/ready` 200, `/api/stats` 200, `POST /api/tasks` 403. |
| Container identity | `uid=1000 gid=1000 groups=1000` (non-root). |
| Controlled restart | Pod deleted; new pod `cloudtaskops-6f788c5c9d-v6wd4` 1/1 Running and `/health` 200 after recovery; PVC still Bound. |

A **template** Secret exists (`k8s/secret.yaml.example`) but no real Secret was
applied during the verified run. The Deployment marks that Secret as optional, so
the app still starts without it.

## Why only one replica?

SQLite stores the data in a single file on a `ReadWriteOnce` volume. A second pod
on another node could not safely share that file. Horizontal scaling would need a
networked database such as PostgreSQL. The manifest therefore sets `replicas: 1`
and uses the `Recreate` strategy (stop the old pod before starting the new one).

## Files

| File | Purpose |
|------|---------|
| `k8s/namespace.yaml` | Creates the `cloudtaskops` namespace to group the resources. |
| `k8s/configmap.yaml` | Non-sensitive settings such as port, log level and `DEMO_MODE`. |
| `k8s/secret.yaml.example` | Template for `SECRET_KEY` and `API_KEY`; copy and edit, never commit real values. |
| `k8s/pvc.yaml` | 1 GiB `ReadWriteOnce` claim mounted at `/app/instance` for SQLite data. |
| `k8s/deployment.yaml` | One replica, probes, resource limits, non-root security context and volumes. |
| `k8s/service.yaml` | `ClusterIP` Service on port 80 forwarding to container port 8000. |
| `k8s/kustomization.yaml` | Applies all the pieces together with a common namespace and labels. |

## Prerequisites

```bash
git clone https://github.com/mandalbikash52012-oss/CloudTaskOps.git && cd CloudTaskOps
minikube start --driver=docker --memory=4096 --cpus=2
kubectl config current-context    # should show minikube
```

The `docker` driver works well on Apple Silicon (arm64). The memory and CPU
flags give the single pod enough room to start comfortably.

## Step 1 — render the manifests first

```bash
kubectl kustomize k8s/
```

This prints the final YAML that would be applied **without changing the cluster**.
In the verified run it produced 152 lines. It is a safe way to catch bad YAML or a
wrong namespace before you deploy.

## Step 2 — build and load the image

```bash
docker build -t cloudtaskops:local .
minikube image load cloudtaskops:local
```

Build the image locally on your arm64 machine, then copy it into minikube.
`minikube image load` is needed because a locally built image is not automatically
visible inside the minikube VM/container. The Deployment uses
`imagePullPolicy: IfNotPresent`, so Kubernetes uses this local copy instead of
trying to download it from a registry.

## Step 3 — optional Secret (not used in the verified run)

```bash
cp k8s/secret.yaml.example k8s/secret.yaml
# Edit k8s/secret.yaml: replace the placeholders with real random values.
echo -n 'your-value' | base64      # helper if you prefer data over stringData
kubectl apply -f k8s/secret.yaml
```

`k8s/secret.yaml` is git-ignored. This step is optional: the Deployment has
`secretRef` with `optional: true`, so the pod starts without it for a local demo.
**The verified run did not apply a real Secret** — do not assume one exists.

## Step 4 — deploy

```bash
kubectl apply -k k8s/
kubectl get all -n cloudtaskops
kubectl get pvc -n cloudtaskops
```

`-k k8s/` means "apply the kustomization in that folder". Check the result: you
should see the namespace, ConfigMap, Service, PVC and Deployment. `kubectl get pvc`
shows whether storage was granted; the demo PVC is `cloudtaskops-data`, 1 GiB,
`ReadWriteOnce`, using minikube's default (`standard`) storage class.

## Step 5 — wait for the rollout and check the endpoints

```bash
kubectl rollout status deployment/cloudtaskops -n cloudtaskops --timeout=180s
kubectl port-forward -n cloudtaskops svc/cloudtaskops 18080:80
```

The first command waits until the new pod is ready; it reported
`deployment "cloudtaskops" successfully rolled out`. The second command makes the
in-cluster Service reachable at `http://127.0.0.1:18080` in a separate terminal.
Why port-forward? The Service is `ClusterIP`, so it has no address outside the
cluster.

In another terminal:

```bash
curl -i http://127.0.0.1:18080/health
curl -i http://127.0.0.1:18080/ready
curl -i http://127.0.0.1:18080/api/stats
curl -i -X POST http://127.0.0.1:18080/api/tasks
```

Observed results:

- `/health` → HTTP 200 with `{"checks":{"database":"ok"},"status":"healthy"}`.
  This is the liveness probe: the process is alive and SQLite answers `SELECT 1`.
- `/ready` → HTTP 200. This is the readiness probe: the app can accept traffic.
- `/api/stats` → HTTP 200 with `total=6`, `completed=2`, `completion_rate=33.3`.
- `POST /api/tasks` → HTTP 403 **forbidden**. This is expected: `DEMO_MODE=true`
  comes from the ConfigMap, so the public demo is read-only.

Probe settings in the manifest: startup `/ready` every 5 s with
`failureThreshold: 12` (up to about one minute for a slow first boot); readiness
`/ready` every 10 s; liveness `/health` every 20 s.

## Step 6 — confirm the container is non-root

```bash
POD=$(kubectl get pods -n cloudtaskops -l app=cloudtaskops -o jsonpath='{.items[0].metadata.name}')
kubectl exec -n cloudtaskops "$POD" -- id
```

Output in the verified run: `uid=1000 gid=1000 groups=1000`. The pod-level
security context sets `runAsNonRoot: true`, `runAsUser: 1000`, `runAsGroup: 1000`
and `fsGroup: 1000`; the container drops all capabilities, disables privilege
escalation and uses a read-only root filesystem (only the PVC and an `emptyDir`
for `/tmp` are writable).

## Step 7 — controlled restart (proves the data survives)

```bash
kubectl delete pod -n cloudtaskops "$POD"
kubectl rollout status deployment/cloudtaskops -n cloudtaskops --timeout=180s
kubectl get pods -n cloudtaskops
curl -i http://127.0.0.1:18080/health
kubectl get pvc -n cloudtaskops
```

Deleting one pod simulates a crash. The Deployment recreates it (new pod
`cloudtaskops-6f788c5c9d-v6wd4` in the verified run), it became 1/1 Running,
`/health` returned 200 again, and the PVC `cloudtaskops-data` stayed Bound
(1 GiB, RWO, `standard`). Because the database lives on the PVC, restart does not
lose the demo data.

## Troubleshooting

```bash
kubectl get pods -n cloudtaskops -o wide
kubectl describe pod -n cloudtaskops -l app=cloudtaskops
kubectl logs -n cloudtaskops -l app=cloudtaskops --tail=100
kubectl get events -n cloudtaskops --sort-by=.lastTimestamp
kubectl describe pvc cloudtaskops-data -n cloudtaskops
```

Why each check helps:

- `get pods -o wide` shows whether the pod is Running and on which node.
- `describe pod` shows events such as `ImagePullBackOff` or failed probes.
- If you see `ImagePullBackOff`, you probably forgot `minikube image load`.
- `logs` shows application errors, including a failed database check.
- `get events` is the cluster's "what just happened" log.
- `describe pvc` explains a Pending claim (for example, no default storage class).
- A 403 on `POST` is not a bug: it is `DEMO_MODE=true` from the ConfigMap.
- If port-forward says the address is in use, another process owns `18080`; pick
  a different local port.

## Cleanup

```bash
kubectl delete -k k8s/
kubectl get all -n cloudtaskops      # should be empty
minikube stop                        # stops the local cluster, keeps its data
minikube delete                      # optional: removes the cluster entirely
```

`kubectl delete -k k8s/` removes everything the kustomization created, including
the PVC — so the demo SQLite data is deleted too. `minikube stop` is enough for a
pause; `minikube delete` removes the whole local cluster.

## Related documentation

- [Monitoring with Prometheus and Grafana](MONITORING.md)
- [Proposed demonstration SLOs](SLO.md)
