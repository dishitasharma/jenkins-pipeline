
# Jenkins Pipeline Template Library

A Python-based toolkit for generating reusable Jenkins pipeline configurations. It provides 15 customizable CI/CD templates, a command-line interface, a REST API, and a recommendation engine to help developers select pipelines based on project requirements.

## Features

- **15 reusable Jenkins pipeline templates** across 9 categories.
- **CLI tool** to list, inspect, search, generate, and recommend templates.
- **FastAPI REST API** for programmatic pipeline generation and recommendations.
- **Intelligent recommendation engine** that scores templates against project requirements.
- **Customizable parameters** for adapting generated pipelines to different projects.
- **Automated test suite** covering the registry, generator, scorer, CLI, and API.
- **Additional deployment files** for supported templates, including a Helm chart for Kubernetes deployments.

## Template Catalogue

| # | Template | Category | Purpose |
|---|---|---|---|
| 1 | Python CI | CI | Build and test Python applications |
| 2 | Node.js CI | CI | Install dependencies, test, and build Node.js applications |
| 3 | Java Maven CI | CI | Build and test Java Maven projects |
| 4 | Java Gradle CI | CI | Build and test Java Gradle projects |
| 5 | Multi-Branch Pipeline | CI/CD | Branch-aware builds, testing, and deployments |
| 6 | Microservices CI/CD | CI/CD | Build and deploy microservices |
| 7 | Database Migration | Database | Automate database migrations |
| 8 | Kubernetes Deployment | Deployment | Deploy applications to Kubernetes using Helm |
| 9 | Ansible Deployment | Infrastructure | Automate infrastructure configuration and deployment |
| 10 | Static Site Deployment | Deployment | Build and deploy static websites |
| 11 | Docker Build & Push | Containers | Build and publish Docker images |
| 12 | Terraform IaC | Infrastructure | Automate infrastructure provisioning |
| 13 | Release Management | Release | Automate release workflows |
| 14 | Security Scan | Security | Integrate security checks into CI pipelines |
| 15 | Performance Test | Testing | Run performance testing workflows |

## Tech Stack

- **Language:** Python
- **API Framework:** FastAPI
- **CLI:** Python
- **Testing:** pytest
- **Pipeline Automation:** Jenkins, Groovy
- **Containers:** Docker
- **Deployment:** Kubernetes, Helm
- **Infrastructure as Code:** Terraform, Ansible

## Project Structure

```text
jenkins-pipeline/
│
├── jenkins_pipeline_lib/
│   ├── core/
│   │   ├── registry.py
│   │   ├── generator.py
│   │   └── scorer.py
│   │
│   ├── cli/
│   │   └── main.py
│   │
│   └── api/
│       └── app.py
│
├── tests/
│   └── test_all.py
│
├── README.md
├── requirements.txt
├── pyproject.toml
└── setup.py
```

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/dishitasharma/jenkins-pipeline.git
cd jenkins-pipeline
```

### 2. Create a virtual environment

Windows:

```powershell
py -m venv venv
.\venv\Scripts\Activate.ps1
```

macOS/Linux:

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

For development and testing:

```bash
pip install -e ".[dev]"
```

## Command-Line Interface

The CLI allows users to interact with the template library directly from the terminal.

Typical operations include:

- Listing available templates.
- Inspecting template details and parameters.
- Searching templates by keyword or category.
- Generating Jenkinsfiles from templates.
- Getting recommendations based on project requirements.

Check the available commands:

```bash
jenkins-pipeline --help
```

For command-specific options:

```bash
jenkins-pipeline list --help
jenkins-pipeline generate --help
jenkins-pipeline recommend --help
```

## REST API

The project includes a FastAPI application for accessing template functionality through HTTP endpoints.

Start the API:

```bash
uvicorn jenkins_pipeline_lib.api.app:app --reload
```

Open the interactive API documentation:

```text
http://127.0.0.1:8000/docs
```

The API exposes functionality for:

- Listing available templates.
- Retrieving template details.
- Searching templates.
- Generating Jenkins pipeline configurations.
- Getting template recommendations.

## Notable Pipeline Capabilities

### Kubernetes Deployment

The Kubernetes deployment template provides a Helm-based deployment workflow.

Key capabilities:

- Helm chart generation.
- Configurable image repository and tag.
- Configurable namespace and deployment settings.
- Helm chart validation using `helm lint`.
- Kubernetes manifest validation using `helm template`.
- Deployment using `helm upgrade --install`.
- Rollout verification.
- Conditional rollback when a previous release exists.

Generated Helm files include:

```text
helm/
├── Chart.yaml
├── values.yaml
└── templates/
    ├── deployment.yaml
    └── service.yaml
```

The deployment requires a configured Jenkins Kubernetes credential, Helm, kubectl, a valid container image, and access to a Kubernetes cluster.

### Multi-Branch CI/CD

The multi-branch pipeline supports branch-specific CI/CD workflows.

Key capabilities:

- Configurable main and development branches.
- Configurable build and test commands.
- Integration testing on selected branches.
- Staging deployment from the development branch.
- Production deployment from the main branch.
- Manual approval before production deployment.
- Configurable production deployment enablement.

The default commands use Makefile targets such as `make build`, `make test`, and `make deploy-staging`. Projects should provide these targets or override the corresponding pipeline parameters.

## Recommendation Engine

The recommendation engine evaluates available templates against project requirements and returns suitable pipeline options.

It helps users identify templates based on factors such as:

- Programming language.
- Project type.
- Build requirements.
- Deployment requirements.
- Infrastructure and tooling needs.

## Running Tests

Run the automated test suite:

```bash
python -m pytest -v
```

**Current test status: 65 automated tests passing.**

The tests validate the Python implementation and generated pipeline content. They do not represent actual execution of every pipeline inside a configured Jenkins environment.

## Configuration and Execution

Generated Jenkins pipelines may require additional configuration before they can run in a real environment.

Depending on the selected template, requirements may include:

- A configured Jenkins instance.
- Required Jenkins plugins and tool installations.
- Jenkins credentials for registries, cloud providers, SSH, or Kubernetes.
- Docker, Helm, kubectl, Terraform, or Ansible installations.
- Valid infrastructure and deployment environments.
- Project-specific build and test commands.

Configure these dependencies in Jenkins and update the relevant template parameters before executing generated pipelines.

## Future Improvements

- Add more language and framework-specific templates.
- Introduce template versioning.
- Add Jenkinsfile syntax validation.
- Expand integration testing against real Jenkins environments.
- Support additional cloud deployment providers.
- Improve recommendation scoring with more project-specific signals.

## Author

**Dishita Sharma**

GitHub: [dishitasharma](https://github.com/dishitasharma)

---
