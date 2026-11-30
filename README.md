
# Aircraft Engine Health Monitoring System

A Python-based engineering application for aircraft engine health monitoring and Remaining Useful Life (RUL) prediction using Object-Oriented Programming, machine learning, and engineering data analysis.

## Project Objectives

- Analyze aircraft engine operational and sensor data.
- Estimate Remaining Useful Life (RUL).
- Train and compare machine learning models.
- Integrate trained models into an OOP-based application.
- Generate engine health assessments and maintenance recommendations.
- Store prediction history using SQLite.
- Develop a graphical user interface for interactive monitoring and visualization.

## Dataset

This project uses the NASA C-MAPSS turbofan engine degradation simulation dataset.

The dataset contains four subsets:

- FD001
- FD002
- FD003
- FD004

Each subset includes:
- Training data (`train_FD00X.txt`)
- Testing data (`test_FD00X.txt`)
- Actual RUL values (`RUL_FD00X.txt`)

Each training and testing data row contains 26 columns:

- 1 engine identifier (`unit_id`)
- 1 operational cycle (`cycle`)
- 3 operational settings
- 21 sensor measurements

RUL targets are capped at 125 cycles during model training.

## Technologies

- Python 3.14
- Pandas
- NumPy
- Scikit-learn
- Joblib
- Matplotlib
- Tkinter (GUI development)
- SQLite (prediction history)

## Machine Learning

Two regression algorithms are compared:

1. Linear Regression
2. Random Forest Regression

The selected Random Forest models use:

- 100 estimators
- Random state: 42
- Group-based 80/20 training-validation split
- Engine-level separation to prevent engine overlap between training and validation data

Separate models are trained for FD001, FD002, FD003, and FD004.

## Model Evaluation

Random Forest achieved lower validation error than Linear Regression on all four
C-MAPSS subsets.

| Subset | Linear Regression MAE | Random Forest MAE | Random Forest RMSE |
|---|---:|---:|---:|
| FD001 | 14.48 | 10.90 | 16.02 |
| FD002 | 16.17 | 11.64 | 16.71 |
| FD003 | 15.00 | 8.21 | 13.07 |
| FD004 | 18.40 | 13.01 | 19.68 |

### Official Test Performance

| Subset | Official Test MAE | Official Test RMSE |
|---|---:|---:|
| FD001 | 13.55 | 18.08 |
| FD002 | 19.63 | 27.91 |
| FD003 | 14.50 | 19.10 |
| FD004 | 21.51 | 29.07 |

### Capped Test Performance

| Subset | Capped Test MAE | Capped Test RMSE |
|---|---:|---:|
| FD001 | 12.48 | 16.86 |
| FD002 | 12.14 | 16.26 |
| FD003 | 12.94 | 17.59 |
| FD004 | 12.81 | 17.76 |

## Object-Oriented Design

The application uses the following classes:

- `Engine`: Stores engine information, sensors, and operating cycles.
- `EngineSensor`: Abstract parent class for sensor types.
- `TemperatureSensor`: Handles temperature measurements.
- `PressureSensor`: Handles pressure measurements.
- `SpeedSensor`: Handles rotational speed measurements.
- `EngineCycle`: Stores operating settings and sensor measurements for a cycle.
- `HealthMonitor`: Analyzes sensor trends.
- `RULPredictor`: Handles model training, loading, and prediction.
- `MaintenanceManager`: Generates provisional maintenance recommendations.
- `Database`: Stores and retrieves prediction records using SQLite.

The design demonstrates inheritance, abstraction, polymorphism, encapsulation, and composition.

## Prediction and Maintenance Workflow

1. Load the selected NASA test subset.
2. Select an engine by its identifier.
3. Construct engine and cycle objects.
4. Extract the latest cycle's operating settings and sensor measurements.
5. Load the corresponding trained Random Forest model.
6. Predict the engine's Remaining Useful Life.
7. Analyze sensor trends.
8. Generate a maintenance recommendation.
9. Save the prediction and associated information in SQLite.

The current provisional maintenance categories are:

- Critical: Predicted RUL of 15 cycles or less.
- Warning: Predicted RUL of 16–40 cycles.
- Normal: Predicted RUL above 40 cycles.

These thresholds are academic demonstration rules, not certified aviation maintenance criteria.

## Database

SQLite is used to maintain prediction history.

Stored information includes:

- Dataset subset
- Engine identifier
- Operating cycle
- Predicted RUL
- Maintenance status
- Maintenance recommendation

## Installation and Setup

Clone the repository:

```bash
git clone https://github.com/YOUR_USERNAME/Aircraft-Engine-Health-Monitoring-System.git
cd Aircraft-Engine-Health-Monitoring-System
```

Create a virtual environment:

```bash
python -m venv .venv
```

Activate it on Windows:

```powershell
.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

## Model Training

Generate the four trained models:

```bash
python train_model.py
```

Compare the regression algorithms:

```bash
python compare_models.py
```

Verify the saved models:

```bash
python verify_models.py
```

Note: Trained `.joblib` model files are not included in the Git repository. Run the training script before using the prediction application.

## Running the Application

Run the main application:

```bash
python main.py
```

The current backend prediction workflow uses FD001, Engine 1 as its demonstration example. The GUI is planned for a subsequent development stage.

## Project Structure

```text
Aircraft-Engine-Health-Monitoring-System/
│
├── .venv/
├── .git/
│
├── dataset/
│   └── CMAPSSData/
│       ├── train_FD001.txt
│       ├── train_FD002.txt
│       ├── train_FD003.txt
│       ├── train_FD004.txt
│       ├── test_FD001.txt
│       ├── test_FD002.txt
│       ├── test_FD003.txt
│       ├── test_FD004.txt
│       ├── RUL_FD001.txt
│       ├── RUL_FD002.txt
│       ├── RUL_FD003.txt
│       └── RUL_FD004.txt
│
├── src/
│   ├── __init__.py
│   ├── engine.py
│   ├── engine_cycle.py
│   ├── engine_sensor.py
│   ├── health_monitor.py
│   ├── maintenance_manager.py
│   ├── rul_predictor.py
│   ├── database.py
│   └── gui.py              # Future GUI
│
├── tests/
│   ├── test_oop.py
│   ├── test_database.py
│   ├── test_database_validation.py
│   ├── test_health_monitor.py
│   ├── test_maintenance_manager.py
│   ├── test_prediction_workflow.py
│   ├── test_backend_errors.py
│   ├── test_backend_integration.py
│   └── test_file_errors.py
│
├── data_inspection/
│   └── inspect_dataset.py
│
├── models/
│
├── database/
│
├── main.py
├── train_model.py
├── compare_models.py
├── verify_models.py
│
├── requirements.txt
├── README.md
├── .gitignore
└── LICENSE
```

## Limitations

- Predictions are estimates based on simulated NASA C-MAPSS data.
- Maintenance recommendations use provisional academic thresholds.
- Sensor trend analysis does not establish actual engine faults.
- The application is an academic engineering project and is not intended for operational aircraft maintenance or flight-safety decisions.
