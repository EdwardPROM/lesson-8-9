import os
import logging
import mlflow
from sklearn.datasets import load_iris
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, log_loss
from prometheus_client import CollectorRegistry, Gauge, push_to_gateway

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# MLflow setup
os.environ["MLFLOW_TRACKING_URI"] = "http://localhost:5000"

PUSHGATEWAY_URL = os.getenv('PUSHGATEWAY_URL', 'http://localhost:9092')

HYPERPARAMETERS = [
    {'n_estimators': 10, 'max_depth': 3, 'min_samples_split': 2},
    {'n_estimators': 50, 'max_depth': 5, 'min_samples_split': 4},
    {'n_estimators': 100, 'max_depth': 7, 'min_samples_split': 6},
    {'n_estimators': 200, 'max_depth': 10, 'min_samples_split': 8},
    {'n_estimators': 500, 'max_depth': 15, 'min_samples_split': 10},
]

def load_data():
    """Load the Iris dataset."""
    iris = load_iris()
    X = iris.data
    y = iris.target
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
    logger.info(f"Dataset loaded: {len(X_train)} train samples, {len(X_test)} test samples")
    return X_train, X_test, y_train, y_test

def train_model(X_train, X_test, y_train, y_test, params):
    """Train a RandomForestClassifier model."""
    model = RandomForestClassifier(
        n_estimators=params['n_estimators'],
        max_depth=params['max_depth'],
        min_samples_split=params['min_samples_split'],
        random_state=42
    )
    model.fit(X_train, y_train)
    y_pred = model.predict(X_test)
    y_proba = model.predict_proba(X_test)
    accuracy = accuracy_score(y_test, y_pred)
    loss = log_loss(y_test, y_proba)
    logger.info(f"Model trained - Accuracy: {accuracy:.4f}, Loss: {loss:.4f}")
    return model, accuracy, loss

def push_to_prometheus(accuracy, loss, run_id):
    
    logger.info(f"Pushing metrics to PushGateway for run_id: {run_id}")
    
    # Create a new registry
    registry = CollectorRegistry()
    
    # Create Gauges for metrics
    accuracy_gauge = Gauge('mlflow_accuracy', 'MLflow model accuracy', registry=registry)
    loss_gauge = Gauge('mlflow_loss', 'MLflow model loss', registry=registry)
    
    # Set metric values
    accuracy_gauge.set(accuracy)
    loss_gauge.set(loss)
    
    try:
        
        push_to_gateway(
            gateway=PUSHGATEWAY_URL,
            job='mlflow_experiment',
            registry=registry
        )
        logger.info("Successfully pushed metrics to PushGateway")
    except Exception as e:
        logger.error(f"Failed to push metrics to PushGateway: {e}")

def log_to_mlflow_only(model, params, accuracy, loss, run_id):

    logger.info(f"Logging to MLflow with run_id: {run_id}")
    
    mlflow.log_params(params)
    
    # Log metrics
    mlflow.log_metric("accuracy", accuracy)
    mlflow.log_metric("loss", loss)
    
    logger.info("Successfully logged")

def main():
    logger.info("Starting MLflow experiment...")
    mlflow.set_experiment("iris_classification")

    X_train, X_test, y_train, y_test = load_data()

    best_accuracy = 0
    best_params = None
    best_model = None

    for i, params in enumerate(HYPERPARAMETERS):
        logger.info(f"Training model {i+1}/{len(HYPERPARAMETERS)}")
        with mlflow.start_run() as run:
            run_id = run.info.run_id
            model, accuracy, loss = train_model(X_train, X_test, y_train, y_test, params)
            
            # Log to MLflow only
            log_to_mlflow_only(model, params, accuracy, loss, run_id)
            
            # Push to Prometheus
            push_to_prometheus(accuracy, loss, run_id)

            if accuracy > best_accuracy:
                best_accuracy = accuracy
                best_params = params
                best_model = model

    logger.info(f"Best model accuracy: {best_accuracy:.4f}")
    logger.info(f"Best model parameters: {best_params}")

    if best_model:
        # Save the best model locally
        os.makedirs("best_model", exist_ok=True)
        import joblib
        joblib.dump(best_model, "best_model/best_model.pkl")
        logger.info("Best model saved to best_model/best_model.pkl")

    logger.info("Training completed.")

if __name__ == "__main__":
    main()
