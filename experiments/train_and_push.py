import os
import sys
import logging
import joblib
import numpy as np
import pandas as pd
from sklearn.datasets import load_iris
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, log_loss
import mlflow
import mlflow.sklearn
from mlflow.tracking import MlflowClient
import requests
from prometheus_client import CollectorRegistry, Gauge, push_to_gateway

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Configuration
MLFLOW_TRACKING_URI = os.getenv('MLFLOW_TRACKING_URI', 'http://localhost:5000')
PUSHGATEWAY_URL = os.getenv('PUSHGATEWAY_URL', 'http://localhost:9091')
EXPERIMENT_NAME = 'iris_classification'
BEST_MODEL_DIR = '../best_model'

# Hyperparameter configurations to try
HYPERPARAMETERS = [
    {'n_estimators': 10, 'max_depth': 3, 'min_samples_split': 2},
    {'n_estimators': 50, 'max_depth': 5, 'min_samples_split': 4},
    {'n_estimators': 100, 'max_depth': 7, 'min_samples_split': 6},
    {'n_estimators': 200, 'max_depth': 10, 'min_samples_split': 8},
    {'n_estimators': 500, 'max_depth': 15, 'min_samples_split': 10},
]

def load_data():

    logger.info("Loading Iris dataset...")
    iris = load_iris()
    X, y = iris.data, iris.target
    
    # Split the data
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    
    logger.info(f"Dataset loaded: {X_train.shape[0]} train samples, {X_test.shape[0]} test samples")
    return X_train, X_test, y_train, y_test

def train_model(X_train, X_test, y_train, y_test, params, run_id):

    logger.info(f"Training model with parameters: {params}")
    
    # Create and train the model
    model = RandomForestClassifier(
        n_estimators=params['n_estimators'],
        max_depth=params['max_depth'],
        min_samples_split=params['min_samples_split'],
        random_state=42
    )
    
    model.fit(X_train, y_train)
    
    # Make predictions
    y_pred = model.predict(X_test)
    y_pred_proba = model.predict_proba(X_test)
    
    # Calculate metrics
    accuracy = accuracy_score(y_test, y_pred)
    loss = log_loss(y_test, y_pred_proba)
    
    logger.info(f"Model trained - Accuracy: {accuracy:.4f}, Loss: {loss:.4f}")
    
    return model, accuracy, loss

def log_to_mlflow(model, params, accuracy, loss, run_id):

    logger.info(f"Logging to MLflow with run_id: {run_id}")
    
    # Set artifact root to local directory
    artifact_root = os.path.abspath("./mlflow_artifacts")
    mlflow.set_tracking_uri("http://localhost:5000")
    
    # Log parameters
    mlflow.log_params(params)
    
    # Log metrics
    mlflow.log_metric("accuracy", accuracy)
    mlflow.log_metric("loss", loss)
    
    # Log model with local artifact root
    mlflow.sklearn.log_model(
        model, 
        "model",
        registered_model_name="iris_classifier"
    )
    
    logger.info("Successfully logged to MLflow")

def push_to_prometheus(accuracy, loss, run_id):
    
    logger.info(f"Pushing metrics to PushGateway for run_id: {run_id}")
    
    try:
        # Create a new registry
        registry = CollectorRegistry()
        
        # Create metrics
        accuracy_gauge = Gauge('mlflow_accuracy', 'MLflow experiment accuracy', 
                              ['run_id', 'experiment'], registry=registry)
        loss_gauge = Gauge('mlflow_loss', 'MLflow experiment loss', 
                          ['run_id', 'experiment'], registry=registry)
        
        # Set metric values
        accuracy_gauge.labels(run_id=run_id, experiment=EXPERIMENT_NAME).set(accuracy)
        loss_gauge.labels(run_id=run_id, experiment=EXPERIMENT_NAME).set(loss)
        
        # Push to gateway
        push_to_gateway(
            gateway=PUSHGATEWAY_URL,
            job='mlflow_experiments',
            registry=registry
        )
        
        logger.info("Successfully pushed metrics to PushGateway")
        
    except Exception as e:
        logger.error(f"Failed to push metrics to PushGateway: {e}")

def find_best_model():

    logger.info("Finding best model...")
    
    client = MlflowClient()
    experiment = client.get_experiment_by_name(EXPERIMENT_NAME)
    
    if not experiment:
        logger.error(f"Experiment '{EXPERIMENT_NAME}' not found")
        return None
    
    # Get all runs and find the best one based on accuracy
    runs = client.search_runs(
        experiment_ids=[experiment.experiment_id],
        order_by=["metrics.accuracy DESC"]
    )
    
    if not runs:
        logger.error("No runs found in experiment")
        return None
    
    best_run = runs[0]
    best_run_id = best_run.info.run_id
    best_accuracy = best_run.data.metrics['accuracy']
    
    logger.info(f"Best model found - Run ID: {best_run_id}, Accuracy: {best_accuracy:.4f}")
    
    return best_run_id

def save_best_model(best_run_id):

    logger.info(f"Saving best model from run {best_run_id}...")
    
    try:
        # Create directory if it doesn't exist
        os.makedirs(BEST_MODEL_DIR, exist_ok=True)
        
        # Download model from MLflow
        client = MlflowClient()
        model_uri = f"runs:/{best_run_id}/model"
        
        # Load model
        model = mlflow.sklearn.load_model(model_uri)
        
        # Save model locally
        model_path = os.path.join(BEST_MODEL_DIR, 'best_model.pkl')
        joblib.dump(model, model_path)
        
        # Save model info
        info_path = os.path.join(BEST_MODEL_DIR, 'model_info.txt')
        with open(info_path, 'w') as f:
            f.write(f"Best Model Information\n")
            f.write(f"Run ID: {best_run_id}\n")
            f.write(f"Model Type: RandomForestClassifier\n")
            f.write(f"Saved at: {model_path}\n")
        
        logger.info(f"Best model saved to {model_path}")
        
    except Exception as e:
        logger.error(f"Failed to save best model: {e}")

def main():

    logger.info("Starting MLflow experiment training...")
    
    mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)
    
    try:
        experiment_id = mlflow.create_experiment(EXPERIMENT_NAME)
        logger.info(f"Created new experiment: {EXPERIMENT_NAME}")
    except mlflow.exceptions.MlflowException:
        experiment = mlflow.get_experiment_by_name(EXPERIMENT_NAME)
        experiment_id = experiment.experiment_id
        logger.info(f"Using existing experiment: {EXPERIMENT_NAME}")
    
    # Load data
    X_train, X_test, y_train, y_test = load_data()
    
    # Train models with different hyperparameters
    run_ids = []
    
    for i, params in enumerate(HYPERPARAMETERS):
        logger.info(f"Training model {i+1}/{len(HYPERPARAMETERS)}")
        
        with mlflow.start_run(experiment_id=experiment_id) as run:
            run_id = run.info.run_id
            run_ids.append(run_id)
            
            model, accuracy, loss = train_model(X_train, X_test, y_train, y_test, params, run_id)
            
            log_to_mlflow(model, params, accuracy, loss, run_id)
            
            push_to_prometheus(accuracy, loss, run_id)
    
    # Find and save best model
    best_run_id = find_best_model()
    if best_run_id:
        save_best_model(best_run_id)
    
    logger.info("Experiment completed!")
    logger.info(f"MLflow UI: {MLFLOW_TRACKING_URI}")
    logger.info(f"PushGateway: {PUSHGATEWAY_URL}")
    logger.info(f"Best model saved in: {BEST_MODEL_DIR}")

if __name__ == "__main__":
    main()
