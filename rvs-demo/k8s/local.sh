# kubectl уже есть внутри контейнера с k3s. передаем ему все что написали после kubectl
kubectl() {
    sudo docker exec -i rvs-k3s kubectl "$@"
}
