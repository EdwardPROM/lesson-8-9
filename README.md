# MLflow + Prometheus PushGateway + Grafana через ArgoCD

Повний пайплайн для запуску та трекінгу ML-експериментів у Kubernetes

Цей проєкт демонструє, як організувати зручний процес експериментів у машинному навчанні: збереження параметрів і метрик у MLflow, пуш метрик у Prometheus, перегляд у Grafana та повністю декларативний деплой через ArgoCD.

---

## 🎯 Основні цілі

* Розгорнути MLflow Tracking Server, MinIO та PostgreSQL у Kubernetes.
* Логувати параметри, метрики та артефакти моделей.
* Автоматично визначити найкращу модель і зберегти її окремо.
* Передавати метрики в Prometheus PushGateway.
* Переглядати результати в Grafana.
* Деплой усіх компонентів через ArgoCD.

---

## 📁 Структура репозиторію

```
mlops-experiments/
├── argocd/
│   └── applications/
│       ├── minio.yaml
│       ├── postgres.yaml
│       ├── mlflow.yaml
│       ├── pushgateway.yaml
│       ├── prometheus.yaml
│       └── grafana.yaml
├── experiments/
│   ├── train_and_push.py
│   └── requirements.txt
├── best_model/
│   └── (з’явиться після тренування)
├── vpc/                         
├── eks/                         
└── README.md
```

---

## 🚀 1. Розгортання інфраструктури

### ▶️ Створення EKS кластеру

```bash
# Ініціалізація Terraform
terraform init -upgrade

# Перегляд плану
terraform plan

# Створення інфраструктури
terraform apply -auto-approve

# Налаштування kubeconfig
aws eks --region eu-central-1 update-kubeconfig --name goit-eks-cluster
kubectl get nodes
```

### ▶️ Застосуйте всі ArgoCD Application:

```bash
kubectl apply -f argocd/applications/minio.yaml
kubectl apply -f argocd/applications/postgres.yaml
kubectl apply -f argocd/applications/mlflow.yaml
kubectl apply -f argocd/applications/pushgateway.yaml
kubectl apply -f argocd/applications/prometheus.yaml
kubectl apply -f argocd/applications/grafana.yaml
```

### ▶️ Перевірте розгортання:

```bash
kubectl get pods -n mlflow
kubectl get pods -n monitoring

kubectl get svc -n mlflow
kubectl get svc -n monitoring
```

---

## 🔧 2. Доступ до інструментів

### MLflow UI

```bash
kubectl port-forward -n mlflow svc/mlflow 5000:5000
```

➡️ [http://localhost:5000](http://localhost:5000)

### PushGateway

```bash
kubectl port-forward -n monitoring svc/pushgateway-prometheus-pushgateway 9091:9091
```

➡️ [http://localhost:9091](http://localhost:9091)

### Prometheus

```bash
kubectl port-forward -n monitoring svc/prometheus-server 9090:80
```

➡️ [http://localhost:9090](http://localhost:9090)

### Grafana

```bash
kubectl port-forward -n monitoring svc/grafana 3000:80
```

➡️ [http://localhost:3000](http://localhost:3000) (admin / admin123)

---

## 🐍 3. Запуск ML-експериментів

Перейдіть у директорію `experiments/`:

```bash
cd experiments
python -m venv venv
source venv/bin/activate     # Linux/Mac
# або
venv\Scripts\activate        # Windows

pip install -r requirements.txt
```

### Запуск тренувального скрипта:

```bash
export MLFLOW_TRACKING_URI="http://localhost:5000"
export PUSHGATEWAY_URL="http://localhost:9091"

python train_and_push.py
```

✅ Скрипт робить:

* тренує кілька моделей з різними параметрами
* логує параметри, метрики та артефакти в MLflow
* пушить accuracy та loss у PushGateway
* обирає найкращу модель
* записує її у `best_model/best_model.pkl`

---

## 📊 4. Моніторинг результатів у Grafana

### Джерело даних Prometheus

У Grafana:

1. **Configuration → Data Sources**
2. **Add data source → Prometheus**
3. URL: `http://127.0.0.1:9090`
4. **Save & Test**

### Explore → Prometheus

Використайте запити:

```
mlflow_accuracy
mlflow_loss
```

## 🔍 5. Швидка перевірка сервісів

### MLflow

```bash
kubectl logs -n mlflow deployment/mlflow
```

### PushGateway

```bash
kubectl get pods -n monitoring -l app.kubernetes.io/name=prometheus-pushgateway
curl http://127.0.0.1:9091/metrics
```

### Prometheus

```bash
curl "http://127.0.0.1:9090/api/v1/query?query=mlflow_accuracy"
```

### Grafana

```bash
kubectl get pods -n monitoring -l app.kubernetes.io/name=grafana
```

---

## 🧹 6. Очищення ресурсів (за потреби)

```bash
kubectl delete -f argocd/applications/
kubectl delete namespace mlflow monitoring
```

---

## ✅ Підсумок

Цей проєкт реалізує повний MLOps-процес:

* трекінг експериментів
* централізоване зберігання моделей
* автоматизація деплою
* метрики в Prometheus
* графіки в Grafana