# Aircraft Engine Health Monitoring System

An intelligent engineering application for monitoring aircraft engine degradation and predicting Remaining Useful Life (RUL) using NASA's C-MAPSS turbofan engine dataset. The application integrates Python object-oriented programming, machine learning, data processing, a graphical user interface, prediction history, and a 3D turbofan visualization.

## 1. Project Overview

The Aircraft Engine Health Monitoring System analyzes engine sensor measurements and estimates the remaining useful life of an engine.

The system supports all four NASA C-MAPSS subsets:

- FD001
- FD002
- FD003
- FD004

Two machine learning algorithms are trained and evaluated:

- Linear Regression
- Random Forest Regression

The application uses the selected trained model to predict RUL, determine a condition category, and provide a maintenance recommendation.

## 2. Main Features

- NASA C-MAPSS dataset processing for all four subsets.
- Engine and engine-cycle management using object-oriented programming.
- Sensor measurement analysis and trend visualization.
- Linear Regression and Random Forest model comparison.
- Trained model storage and loading using Joblib.
- Remaining Useful Life prediction.
- Engine condition classification and maintenance recommendations.
- Tkinter-based graphical user interface.
- Interactive 3D turbofan visualization.
- Prediction history stored using SQLite.
- Model verification and performance evaluation.

## 3. Project Directory Structure

```text
Aircraft-Engine-Health-Monitoring-System/
│
├── assets/
│   └── engine/
│       └── turbofan_license.txt
│
├── data_inspection/
│   └── [Database and data-inspection files]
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
├── models/
│   ├── FD001_capped125_random_forest.joblib
│   ├── FD002_capped125_random_forest.joblib
│   ├── FD003_capped125_random_forest.joblib
│   └── FD004_capped125_random_forest.joblib
│
├── src/
│   ├── __init__.py
│   ├── database.py
│   ├── engine_cycle.py
│   ├── engine_sensor.py
│   ├── engine.py
│   ├── gui.py
│   ├── health_monitor.py
│   ├── maintenance_management.py
│   ├── rul_predictor.py
│   └── turbofan_viewer.py
│
├── tests/
│   └── [Project test files]
│
├── .gitignore
├── compare_models.py
├── LICENSE
├── main.py
├── README.md
├── requirements.txt
├── train_model.py
└── verify_model.py
```

**Directory descriptions**

| Directory/File | Purpose |
|---|---|
| `assets/` | Stores application assets and 3D model licensing information. |
| `assets/engine/` | Contains the turbofan model license file. |
| `data_inspection/` | Contains database and data-inspection files. |
| `dataset/CMAPSSData/` | Contains NASA C-MAPSS training, testing, and RUL files. |
| `models/` | Stores the trained Random Forest models for all four subsets. |
| `src/` | Contains the application's classes, GUI, database, prediction, and visualization modules. |
| `tests/` | Contains project testing files. |
| `compare_models.py` | Compares the performance of the selected machine learning algorithms. |
| `main.py` | Provides the application's main execution and backend integration. |
| `train_model.py` | Trains and saves the machine learning models. |
| `verify_model.py` | Checks the saved models and their prediction functionality. |
| `requirements.txt` | Lists the Python dependencies. |
| `.gitignore` | Specifies files and directories excluded from Git tracking. |
| `LICENSE` | Contains the project's software license information. |

## 4. Requirements

- Python 3.14 or a compatible Python environment.
- pip package manager.
- NASA C-MAPSS dataset files.
- Required Python packages listed in `requirements.txt`.

The application uses Python libraries including:

- Tkinter and ttk
- NumPy
- Pandas
- Scikit-learn
- Joblib
- Matplotlib
- SQLite3
- VTK

Install the dependencies using the instructions below.

## 5. Installation and Setup

Open PowerShell or a terminal in the project root directory.

### Step 1: Create a virtual environment

```powershell
python -m venv .venv
```

### Step 2: Activate the virtual environment

```powershell
.venv\Scripts\Activate.ps1
```

If PowerShell blocks script execution, use the following command for the current terminal session:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Then activate the environment again.

### Step 3: Install dependencies

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## 6. How to Run the Application

Run all commands from the project root directory.

### Step 1: Train the machine learning models

```powershell
python train_model.py
```

This script processes the training datasets, trains the selected algorithms, evaluates their performance, and saves the trained Random Forest models in the `models/` directory.

Run this step when the models need to be generated or retrained.

### Step 2: Verify the trained models

```powershell
python verify_model.py
```

This checks the saved models and verifies that they can produce valid predictions.

### Step 3: Launch the application

```powershell
python main.py
```

The graphical interface opens, allowing the user to select an engine subset and engine unit, analyze its condition, view the predicted RUL, inspect sensor information, review maintenance recommendations, and access prediction history.

## 7. Machine Learning Methodology

The project uses supervised regression to estimate the Remaining Useful Life of turbofan engines.

### Input Features

The model uses 25 input features:

- 1 engine cycle feature.
- 3 operational setting features.
- 21 sensor measurement features.

### Algorithms

**Linear Regression**

Used as a baseline regression algorithm.

**Random Forest Regression**

Used as the alternative regression algorithm. Its performance is compared against Linear Regression using validation metrics.

### Target Processing

The training target is capped at 125 cycles:

`RUL_target = min(actual_RUL, 125)`

This is a modelling decision used during training. It does not mean that an aircraft engine has a physical maximum remaining life of 125 cycles.

### Evaluation Metrics

The models are evaluated using:

- Mean Absolute Error (MAE)
- Root Mean Squared Error (RMSE)

Validation is performed using engine-level separation to reduce data leakage between training and validation engines.

## 8. Prediction and Maintenance Workflow

1. The user selects a C-MAPSS subset.
2. The user selects an engine unit.
3. The application loads the engine's available sensor measurements.
4. The final observed engine cycle is passed to the trained prediction model.
5. The model estimates the engine's remaining useful life.
6. The Health Monitor analyzes sensor trends.
7. The Maintenance Manager generates a condition category and recommendation.
8. The prediction and related information are stored in the SQLite database.
9. The GUI displays the results and prediction history.

## 9. Important Limitations

- The system is an educational engineering application, not a certified aircraft maintenance or safety system.
- Maintenance categories and thresholds are project-defined heuristics, not official aviation maintenance regulations.
- The 3D turbofan animation is a visual demonstration. Its fan RPM control does not represent real-time engine telemetry or measured C-MAPSS engine RPM.
- RUL predictions are estimates produced by trained machine learning models and should not be treated as guaranteed engine-life measurements.
- Model performance depends on the dataset, preprocessing procedure, training configuration, and selected algorithm.

## 10. 3D Model Attribution

The turbofan 3D model is attributed to:

**Creator:** Parth Parmar (Engine-X)  
**License:** CC BY-NC 4.0  
**Source:** https://engx3d.com/3d-models/turbofan-engine

Refer to `assets/engine/turbofan_license.txt` for the associated licensing information.

## 11. Academic and Project Information

**Project:** Aircraft Engine Health Monitoring System  
**Course:** MCT-245L – Advanced Computing Lab  
**Institution:** University of Engineering and Technology, Lahore

This project demonstrates the integration of object-oriented programming, machine learning, engineering data analysis, graphical user interface development, database management, and 3D visualization in an engineering software application.