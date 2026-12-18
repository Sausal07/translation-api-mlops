# Translation API -- MLOps Pipeline


## Project Overview

The project establishes an MLOps workflow for serving translation models
through a FastAPI application.

The application code is packaged into a Docker image and published to
GHCR. Large translation model files are deliberately kept outside the
application image. At runtime, the selected model directory is mounted
into the container using a read-only Docker volume.

MLflow is used for experiment tracking, artifact management, model
metadata, and model version registration. PostgreSQL stores MLflow
backend metadata, while model artifacts are stored on the storage
machine's local filesystem.

The current workflow supports downloading an explicit MLflow model
version to staging and serving it through the FastAPI Docker image.


## Architecture

### 1. Application CI and container delivery

``` text
                  Developer
                      |
                      v
                 Git Repository
                      |
                      v
              GitHub Actions CI
                      |
             +--------+--------+
             |        |        |
             v        v        v
         Install    Pytest   Coverage
       Dependencies  Tests   Report
                      |
                      v
                Docker Build
                      |
                      v
               Docker Image
                      |
                      v
                     GHCR
                      |
                      v
           Deployment Environment
                      |
                      v
               Docker Container
                      |
                      v
                FastAPI Service
                      |
                      v
             Mounted Translation Model
```
## Technology Stack

  Area                          Technology
  ----------------------------- ----------------------------------
  API framework                 FastAPI
  Language                      Python
  Testing                       Pytest
  Coverage                      Pytest coverage
  Containerization              Docker
  CI                            GitHub Actions
  Container registry            GitHub Container Registry (GHCR)
  Model management              MLflow
  MLflow backend store          PostgreSQL
  MLflow artifact store         Local filesystem
  Translation runtime           CTranslate2
  Training framework metadata   OpenNMT
  Deployment                    Docker on Linux servers
  Network                       Internal network / VPN
.

### Branch 1 --- MLOps Cycle for Translation 1

Resolve application import issues during the CI Docker build.

-   Fixed import-related problems affecting the application during CI.  
-   This branch was subsequently deleted.

### Branch 2 --- MLOps Cycle for Translation 2

Separate model files from the application Docker image.

Important outcomes:

-   Identified that large translation model files should not be included
    in the GitHub CI Docker build.
-   Implemented Docker volume mapping to provide model files to the
    running container.
-   Established the separation between application image and translation
    model.
-   Discussed deployment procedures using GHCR.
-   Discussed the directory structure required for MLflow model
    versioning.
-   Established the initial approach of registering already-converted
    CTranslate2 model directories in MLflow.

The registration script initially manages an existing deployable model
artifact. It does not perform model training or CTranslate2 conversion.

Initial model lifecycle:

``` text
Manual OpenNMT Training
          |
          v
CTranslate2 Conversion
          |
          v
Quantization
          |
          v
Evaluation
          |
          v
MLflow Registration
```

At this stage, training and conversion remain separate from MLflow
registration.

### Branch 3 --- MLOps Cycle for Translation 3

Initial MLflow and PostgreSQL setup exploration.

-   Explored MLflow and PostgreSQL setup on the storage machine.
-   This branch was subsequently deleted.
-   Its implementation work was continued in Branch 4.

### Branch 4 --- MLOps Cycle for Translation 4

Implement the MLflow infrastructure and model registration
workflow on the storage machine.

Completed implementation steps:

1.  Installed PostgreSQL.
2.  Created the MLflow database and database user.
3.  Created `/opt/mlflow`.
4.  Installed MLflow in a Python virtual environment.
5.  Configured local filesystem artifact storage.
6.  Upgraded the MLflow database schema.
7.  Started and tested the MLflow server.
8.  Tested the MLflow UI.
9.  Connected the training machine.
10. Tested parameter and artifact logging.
11. Verified PostgreSQL metadata storage.
12. Verified artifact storage on the filesystem.
13. Configured MLflow to run as a systemd service.

Also resolved an MLflow UI CORS issue by configuring the relevant
environment variable in the MLops environment configuration.

#### MLflow storage architecture

``` text
Storage Machine
      |
      +-----------------------------+
      |                             |
      v                             v
 PostgreSQL                    Local Filesystem
 mlflow_db                     /opt/mlflow/artifacts/
      |
      v
 MLflow Backend Metadata
```

#### Initial registered model example

Registered model:

``` text
translation-en-il-high-resource
```

Metadata:

  Attribute             Example value
  --------------------- ------------------------
  Model folder          `en-il-high-resource`
  Training framework    `OpenNMT`
  Serving runtime       `CTranslate2`
  Quantization          `int8`
  Device                `cpu`
  Source language       `eng-latn`
  Model format          `ctranslate2`
  Training checkpoint   `model_step_100000.pt`
  Dataset version       `dataset_v1`
  BLEU                  `34.80`

Model registration command:

``` bash
python register_ctranslate2_model.py \
  --model-dir /opt/model-incoming/en-il-high-resource \
  --registered-model-name translation-en-il-high-resource \
  --model-folder en-il-high-resource \
  --quantization int8 \
  --source-language eng-latn \
  --training-checkpoint model_step_100000.pt \
  --dataset-version dataset_v1 \
  --bleu 34.8
```


### Branch 5 --- MLOps Cycle for Translation 5
Resolve MLflow environment compatibility and deploy a
selected model version to staging.

Important work:

-   Created an MLflow-compatible Python environment on staging using docker.
-   Matched the storage machine's Python and MLflow versions: Python
    3.10 and MLflow 3.16.
-   Used Python 3.10 Docker images for the MLflow-related environment
    and download operations.
-   Avoided modifying the existing application deployment.
-   Connected staging to the MLflow server on the storage machine.
-   Worked on downloading an explicit registered model version to
    staging using docker.
-   Prepared the downloaded model for use by the existing FastAPI image
    through Docker volume mapping.

Note: The staging server can access the MLflow server on the storage machine.
Production cannot directly access the MLflow server.

The detailed model download and deployment procedure is described below.

------------------------------------------------------------------------

### CI stages

``` text
Git Repository
      |
      v
Install Dependencies
      |
      v
Run Pytest
      |
      v
Generate Coverage
      |
      v
Build Docker Image
      |
      v
Publish Image to GHCR
```

A successful CI run should satisfy:

-   Dependencies install successfully.
-   Pytest tests pass.
-   Coverage report is generated.
-   Docker image builds successfully.
-   Image publication to GHCR succeeds when the workflow includes the
    publishing step.

------------------------------------------------------------------------

## MLflow Architecture

### Storage machine responsibilities

The storage machine hosts:

1.  MLflow Tracking Server.
2.  PostgreSQL backend store.
3.  Local filesystem artifact store.
4.  Registered model metadata and versions.

The artifact directory used in this setup is:

``` text
/opt/mlflow/artifacts/
```

The MLflow server listens on port `5000`.

### Storage layout

``` text
/opt/mlflow/
|
+-- venv/
|
+-- artifacts/
|
+-- configuration/
|
+-- logs/
```

The exact configuration, log, and virtual environment directory names
should match the actual storage-machine setup.

### PostgreSQL backend store

The database configuration used in the implementation:

  Setting         Value
  --------------- ---------------
  Database        `mlflow_db`
  Database user   `mlflow_user`
  Host            `127.0.0.1`
  Port            `5432`

The database password must be supplied securely through the server's
environment configuration. Do not commit credentials to Git.

### MLflow server command

Example server command:

``` bash
mlflow server \
  --backend-store-uri "postgresql+psycopg2://${MLFLOW_DB_USER}:${MLFLOW_DB_PASSWORD}@${MLFLOW_DB_HOST}:${MLFLOW_DB_PORT}/${MLFLOW_DB_NAME}" \
  --serve-artifacts \
  --artifacts-destination /opt/mlflow/artifacts \
  --host 0.0.0.0 \
  --port 5000
```

The environment variables must be configured before starting the server.

Example non-secret environment variables:

``` bash
export MLFLOW_DB_USER="mlflow_user"
export MLFLOW_DB_NAME="mlflow_db"
export MLFLOW_DB_HOST="127.0.0.1"
export MLFLOW_DB_PORT="5432"
```

Set `MLFLOW_DB_PASSWORD` through a secure environment or
secret-management mechanism. Do not put the real password in this README
or source control.

------------------------------------------------------------------------


### Model lifecycle

``` text
Existing Trained Model
        |
        v
CTranslate2 Model Directory
        |
        v
Model Registration Script
        |
        v
MLflow Run and Artifacts
        |
        v
Registered Model
        |
        v
Model Version
```
------------------------------------------------------------------------
### Completed 

-   Git repository and branch workflow.
-   FastAPI application.
-   Basic automated tests.
-   Docker containerization.
-   GitHub Actions CI.
-   Docker image publication to GHCR.
-   Separation of model files from the application image.
-   MLflow and PostgreSQL setup on the storage machine.
-   Local filesystem artifact storage.
-   Initial model registration and versioning.
-   MLflow connectivity from staging.

### Next steps

**M4 --- Staging model deployment**

-   Complete and validate `download_model.py`.
-   Download an explicit MLflow model version.
-   Verify the model directory and files.
-   Run the FastAPI image with the downloaded model.
-   Perform translation validation on staging.

**M5 --- Production model promotion**

-   Transfer the exact validated model version to production through the
    approved network path.
-   Verify model identity and checksum.
-   Deploy the same application image and model version.
-   Validate production API behavior.

**M6 --- Deployment automation**

-   Automate model download.
-   Automate deployment-directory preparation.
-   Add deployment validation.
-   Introduce controlled model promotion.
-   Automate deployment through scripts or CI/CD when the infrastructure
    and access model permit it.


