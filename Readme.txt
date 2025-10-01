Quick overview

ai-test namespace.

# 1) Ensure kubectl and helm are configured to target the EKS cluster
kubectl config current-context

# 2) Create namespace
kubectl create ns ai-test

# 3) Install metrics-server (HPA needs this)
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml

# 4) Install KEDA
helm repo add keda https://kedacore.github.io/charts
helm repo update
helm install keda keda/keda --namespace keda --create-namespace

# 5) Install kube-prometheus-stack (Prometheus + Grafana + Prometheus Operator)
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
helm install monitoring prometheus-community/kube-prometheus-stack --namespace ai-test --create-namespace

# Wait until pods in ai-test and keda are running:
kubectl get pods -n ai-test
kubectl get pods -n keda


A small FastAPI inference service that exposes:

## The inference app (FastAPI + prometheus metrics)
Create main.py script and Dockerfile

Build & push:
docker build -t <your-dockerhub-username>/ai-inference:latest -f app/Dockerfile app
docker push <your-dockerhub-username>/ai-inference:latest

#### Kubernetes manifests ###
create below files:
ai-deployment.yaml

apply the files:

kubectl apply -f k8s/ai-deployment.yaml
kubectl get svc -n ai-test
kubectl get deploy -n ai-test

Expose externally through Loadbalancer

kubectl apply -f k8s/ai-lb.yaml

### Make Prometheus scrape the app ###

used kube-prometheus-stack (Prometheus Operator). Create a ServiceMonitor so Prometheus scrapes /metrics.

k8s/servicemonitor.yaml

kubectl apply -f k8s/servicemonitor.yaml

Prometheus picked up the target:

# port-forward Prometheus or access Prometheus UI via kube-prometheus-stack service
kubectl -n ai-test port-forward svc/monitoring-kube-prometheus-prometheus 9090:9090

controlplane ~/k8s ✦ ✖ kubectl -n ai-test port-forward svc/monitoring-grafana 3000:80
Forwarding from 127.0.0.1:3000 -> 3000
Forwarding from [::1]:3000 -> 3000

#### Install KEDA Prometheus scaler and ScaledObject ####
KEDA’s Prometheus scaler queries Prometheus and scales based on the result. I have scale by requests per second.

Create k8s/keda-scaledobject.yaml

kubectl apply -f k8s/keda-scaledobject.yaml

kubectl get scaledobject -n ai-test
kubectl describe scaledobject ai-inference-scaledobject -n ai-test


#### Optional: HPA (CPU-based) fallback ####
Create k8s/hpa.yaml

kubectl apply -f k8s/hpa.yaml
kubectl get hpa -n ai-test


HPA works only if metrics-server is installed.

#### Load test to trigger scaling ####

From my local machine, run a load generator.

GO111MODULE=on go get -u github.com/rakyll/hey


Run this script to send POSTs to /predict:

hey -n 10000 -c 80 -m POST -H "Content-Type: application/json" -d '{"text":"hello world"}' http://<LOADBALANCER_IP>/predict


Watch pods scale up:

kubectl get deploy ai-inference -n ai-test -w
kubectl get pods -n ai-test -o wide


watch KEDA logs:

kubectl logs -l app=keda-operator -n keda --tail 200


And Prometheus metrics to see the query result:

kubectl -n ai-test port-forward svc/monitoring-kube-prometheus-prometheus 9090:9090
# then open http://localhost:9090/graph and paste:
increase(http_requests_total{endpoint="/predict"}[1m]) / 60


#### Grafana: visualize metrics ####

kubectl -n ai-test port-forward svc/monitoring-grafana 3000:80


Created a simple dashboard:

Panel 1: increase(http_requests_total{endpoint="/predict"}[1m]) / 60 — Requests per second for /predict.

Panel 2: histogram_quantile(0.95, sum(rate(http_request_latency_seconds_bucket{endpoint="/predict"}[5m])) by (le)) — 95th percentile latency.

Panel 3: sum(kube_deployment_status_replicas{deployment="ai-inference"}) — current replicas.





