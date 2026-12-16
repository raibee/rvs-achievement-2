#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
source k8s/local.sh

# для локальной учебной Ubuntu, внутрь контейнера с k3s ставится весь узел
if sudo docker inspect --type container rvs-k3s >/dev/null 2>&1; then
    sudo docker start rvs-k3s
else
    sudo docker run -d --privileged --name rvs-k3s --hostname rvs-k3s \
        -p 127.0.0.1:30083:30083 -p 127.0.0.1:18080:80 \
        -v rvs-k3s-store:/var/lib/rancher/k3s rancher/k3s:v1.37.3-k3s1 \
        server --disable=metrics-server --snapshotter=native --kubelet-arg=runtime-request-timeout=10m
fi

# docker и k3s хранят образы отдельно, поэтому после сборки загружаем их в k3s
sudo docker build -t rvs-demo-api:ordered-v1 .
sudo docker image inspect postgres:17-alpine >/dev/null 2>&1 || sudo docker pull postgres:17-alpine
for i in {1..60}; do
    if kubectl get node rvs-k3s >/dev/null 2>&1; then break; fi
    sleep 2
done
kubectl wait --for=condition=Ready node/rvs-k3s --timeout=180s
sudo docker save --platform linux/amd64 rvs-demo-api:ordered-v1 postgres:17-alpine | \
    sudo docker exec -i rvs-k3s ctr --address /run/k3s/containerd/containerd.sock -n k8s.io images import --no-unpack -

bash k8s/apply.sh
