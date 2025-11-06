import os
import sys
import logging
import mlflow
import mlflow.sklearn
from sklearn.datasets import load_iris
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, log_loss
import pandas as pd
import numpy as np

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Hyperparameter configurations to try
HYPERPARAMETERS = [
    {'n_estimators': 10, 'max_depth': 3, 'min_samples_split': 2},
    {'n_estimators': 50, 'max_depth': 5, 'min_samples_split': 4},
    {'n_estimators': 100, 'max_depth': 7, 'min_samples_split': 6},
    {'n_estimators': 200, 'max_depth': 10, 'min_samples_split': 8},
    {'n_estimators': 500, 'max_depth': 15, 'min_samples_split': 10}
]

def load_data():

    logger.info("Loading Iris dataset...")
    iris = load_iris()
    X, y = iris.data, iris.target
    
    # Split the data
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    
    logger.info(f"Dataset loaded: {len(X_train)} train samples, {len(X_test)} test samples")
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
    
    # Set MLflow tracking URI
    mlflow.set_tracking_uri("http://localhost:5000")
    
    # Log parameters
    mlflow.log_params(params)
    
    # Log metrics
    mlflow.log_metric("accuracy", accuracy)
    mlflow.log_metric("loss", loss)
    
    # Log model (with error handling)
    try:
        mlflow.sklearn.log_model(
            model, 
            "model",
            registered_model_name="iris_classifier"
        )
        logger.info("Model logged to MLflow successfully")
    except Exception as e:
        logger.warning(f"Could not log model: {e}")
        # Continue without model logging
    
    logger.info("Successfully logged to MLflow")

def main():

    logger.info("Starting MLflow experiment ...")
    
    # Set up MLflow
    mlflow.set_tracking_uri("http://localhost:5000")
    mlflow.set_experiment("iris_classification")
    
    # Load data
    X_train, X_test, y_train, y_test = load_data()
    
    best_accuracy = 0
    best_model = None
    best_params = None
    
    # Train models with different hyperparameters
    for i, params in enumerate(HYPERPARAMETERS, 1):
        logger.info(f"Training model {i}/{len(HYPERPARAMETERS)}")
        
        with mlflow.start_run():
            # Train model
            model, accuracy, loss = train_model(X_train, X_test, y_train, y_test, params, mlflow.active_run().info.run_id)
            
            # Log to MLflow
            log_to_mlflow(model, params, accuracy, loss, mlflow.active_run().info.run_id)
            
            # Track best model
            if accuracy > best_accuracy:
                best_accuracy = accuracy
                best_model = model
                best_params = params
    
    # Save best model details
    logger.info(f"Best model accuracy: {best_accuracy:.4f}")
    logger.info(f"Best model parameters: {best_params}")
    
    # Create best_model directory if it doesn't exist
    os.makedirs("../best_model", exist_ok=True)
    
    # Save best model to disk
    import joblib
    joblib.dump(best_model, "../best_model/best_model.pkl")
    logger.info("Best model saved to best_model/best_model.pkl")
    
    logger.info("Training completed!")

if __name__ == "__main__":
    main()
