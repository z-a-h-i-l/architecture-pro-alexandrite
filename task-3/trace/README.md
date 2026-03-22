# Jaeger в Minikube с сервисами

## Описание
Развертывание Jaeger в Minikube с двумя сервисами, которые:
1. Взаимодействуют между собой
2. Отправляют трейсы в Jaeger

## Требования
- Minikube
- kubectl
- Docker

## Установка

### Сборка контейнеров
```bash
docker build -f ./services/service-a/Dockefile -t service-a:latest ./services/service-a/

docker build -f ./services/service-b/Dockefile -t service-b:latest ./services/service-b/
```
### 1. Запуск Minikube 
```bash
minikube start --addons=ingress 
```
Ingress нужен для вызовов

### 2. Установка cert-manager
```bash
kubectl apply -f https://github.com/cert-manager/cert-manager/releases/download/v1.16.1/cert-manager.yaml
```

### 3. Развертывание Jaeger
```bash
kubectl apply -f https://github.com/open-telemetry/opentelemetry-operator/releases/latest/download/opentelemetry-operator.yaml
kubectl apply -f k8s/jaeger-instance.yaml
kubectl port-forward deployment/jaeger-inmemory-instance-collector 8080:16686
```

### 4. Сборка и деплой сервисов
```bash
minikube image load service-a:latest
minikube image load service-b:latest

# Применение конфигураций
kubectl apply -f k8s/service-a-deployment.yaml
kubectl apply -f k8s/service-a-service.yaml
kubectl apply -f k8s/service-b-deployment.yaml
kubectl apply -f k8s/service-b-service.yaml

# Ожидание готовности всех подов
kubectl wait --for=condition=ready pod -l app=jaeger --timeout=120s
kubectl wait --for=condition=ready pod -l app=service-a --timeout=60s
kubectl wait --for=condition=ready pod -l app=service-b --timeout=60s


# Или через port-forward для service-a
kubectl port-forward service/service-a 8080:8080
curl http://localhost:8080/order/test-order-123
```
## Проверка работы

### Доступ к Jaeger UI
```bash
kubectl port-forward svc/simplest-query 16686:16686
```
Откройте в браузере: http://localhost:16686

### Тестирование сервисов
```bash
# Вызов service-a, который вызывает service-b
kubectl exec -it $(kubectl get pods -l app=service-a -o jsonpath='{.items[0].metadata.name}') -- wget -qO- http://service-a:8080
```