
# Jenkins Pipeline Template Library

A Python-based toolkit for discovering, recommending, and generating reusable Jenkins CI/CD pipelines. It provides **15 pipeline templates across 9 categories**, a command-line interface, a FastAPI REST API, and a template recommendation engine.

Build consistent Jenkins pipelines faster without starting every CI/CD workflow from scratch.

## Overview

Managing Jenkins pipelines across different projects often involves repeatedly writing similar configuration files, maintaining deployment workflows, and adapting pipelines to different technology stacks.

The Jenkins Pipeline Template Library addresses this by providing reusable pipeline configurations with a centralized registry, recommendation engine, and automated file generator.

## Features

- **15 reusable pipeline templates** covering Python, Node.js, Java, Docker, Kubernetes, Terraform, Ansible, and more.
- **Template registry** to organize and retrieve templates by ID and category.
- **Recommendation engine** that scores templates against project descriptions and technology tags.
- **Jenkinsfile generator** to generate pipeline configurations and supporting files.
- **Command-line interface** for listing, searching, inspecting, recommending, and generating templates.
- **REST API built with FastAPI** for accessing templates and recommendations programmatically.
- **Interactive API documentation** through Swagger UI and ReDoc.
- **Automated tests** covering registry, recommendation, generation, and API functionality.

## Tech Stack

| Technology | Purpose |
|---|---|
| Python | Core implementation |
| Jenkins / Groovy | CI/CD pipeline definitions |
| FastAPI | REST API |
| Pydantic | Request and response validation |
| Uvicorn | ASGI server |
| Pytest | Automated testing |
| Setuptools | Python package configuration |

## Template Catalogue

The library includes 15 templates across 9 categories.

| Template ID | Pipeline | Category |
|---|---|---|
| `python-ci` | Python CI Pipeline | CI |
| `nodejs-ci` | Node.js CI Pipeline | CI |
| `java-maven-ci` | Java Maven CI Pipeline | CI |
| `java-gradle-ci` | Java Gradle CI Pipeline | CI |
| `docker-build-push` | Docker Build & Push Pipeline | Docker |
| `kubernetes-deploy` | Kubernetes Deployment Pipeline | Deployment |
| `terraform-iac` | Terraform Infrastructure Pipeline | Infrastructure |
| `ansible-deploy` | Ansible Deployment Pipeline | Deployment |
| `microservices-ci-cd` | Microservices CI/CD Pipeline | CI/CD |
| `static-site-deploy` | Static Site Deployment Pipeline | Deployment |
| `database-migration` | Database Migration Pipeline | Database |
| `security-scan` | Security Scanning Pipeline | Security |
| `release-management` | Release Management Pipeline | Release |
| `multi-branch-pipeline` | Multi-Branch Pipeline | CI |
| `performance-test` | Performance Testing Pipeline | Testing |

## Getting Started

### Prerequisites

- Python 3.10 or later
- pip
- Jenkins (for executing generated pipelines)

### Installation

Clone the repository:

```bash
git clone https://github.com/dishitasharma/jenkins-pipeline.git
cd jenkins-pipeline
```

Install the project and development dependencies:

```bash
python -m pip install -e ".[dev]"
```

On Windows, you can use `py` instead of `python`.

### Verify Installation

```bash
jenkins-pipeline-lib --help
```

## Command-Line Interface

The CLI provides a convenient way to interact with the template library directly from the terminal.

### List Templates

```bash
jenkins-pipeline-lib list
```

Filter templates by category:

```bash
jenkins-pipeline-lib list --category ci
```

### Inspect a Template

```bash
jenkins-pipeline-lib info python-ci
```

### Generate Pipeline Files

```bash
jenkins-pipeline-lib generate python-ci --output ./my-project
```

Override template parameters:

```bash
jenkins-pipeline-lib generate python-ci --param PYTHON_VERSION=3.12
```

### Get Recommendations

Find suitable templates based on a project description and technology tags:

```bash
jenkins-pipeline-lib recommend --description "Node.js REST API with Docker deployment" --tag docker
```

### Search Templates

```bash
jenkins-pipeline-lib search docker
```

### List Categories

```bash
jenkins-pipeline-lib categories
```

## REST API

The project exposes a FastAPI-based REST API with eight application endpoints.

### Start the Server

```bash
uvicorn jenkins_pipeline_lib.api.app:app --reload --port 8000
```

The API will be available at:

- **Swagger UI:** http://localhost:8000/docs
- **ReDoc:** http://localhost:8000/redoc
- **OpenAPI schema:** http://localhost:8000/openapi.json

### API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | API information |
| GET | `/templates` | List available templates |
| GET | `/templates/{template_id}` | Retrieve template details |
| GET | `/templates/{template_id}/jenkinsfile` | Retrieve a template's Jenkinsfile |
| GET | `/categories` | List available categories |
| GET | `/categories/{category_name}/templates` | Retrieve templates by category |
| POST | `/recommend` | Recommend templates for a project |
| GET | `/search` | Search templates |

### Recommendation API Example

**Request:**

```http
POST /recommend
Content-Type: application/json
```

```json
{
  "description": "Python Flask API with Docker deployment",
  "tags": ["python", "docker", "aws"],
  "top_n": 3
}
```

The recommendation endpoint evaluates the project description and tags to return ranked template matches.

## Architecture

The project is organized into separate modules for template management, recommendation, generation, CLI interaction, and API access.

```text
jenkins-pipeline/
│
├── jenkins_pipeline_lib/
│   ├── core/
│   │   ├── registry.py
│   │   ├── scorer.py
│   │   └── generator.py
│   │
│   ├── cli/
│   │   └── main.py
│   │
│   ├── api/
│   │   └── app.py
│   │
│   └── templates/
│
├── tests/
│   └── test_all.py
│
├── Jenkinsfile
├── index.html
├── pyproject.toml
├── requirements.txt
├── setup.py
├── .flake8
└── README.md
```

### Core Components

| Component | Responsibility |
|---|---|
| `registry.py` | Stores and retrieves pipeline template metadata |
| `scorer.py` | Scores and ranks templates based on project requirements |
| `generator.py` | Generates Jenkinsfiles and supporting project files |
| `cli/main.py` | Implements the command-line interface |
| `api/app.py` | Exposes template operations through REST endpoints |

## Running Tests

Install the development dependencies:

```bash
python -m pip install -e ".[dev]"
```

Run the test suite:

```bash
pytest -v
```

Run with coverage:

```bash
pytest --cov=jenkins_pipeline_lib --cov-report=term-missing
```

**Current test status: 25 tests passing.**

The tests cover:

- Template registry and metadata validation
- Template retrieval and category filtering
- Recommendation scoring and ranking
- Jenkinsfile and supporting-file generation
- REST API endpoints and error handling

## Future Improvements

Potential directions for extending the project include:

- Additional pipeline templates and technology integrations
- More advanced recommendation strategies
- Template validation and configuration checks
- Pipeline execution and deployment integrations
- Expanded integration and end-to-end testing

## Author

**Dishita Sharma**

B.Tech Computer Science and Engineering

[GitHub](https://github.com/dishitasharma) · [LinkedIn](https://www.linkedin.com/)

---

If you find this project useful, consider giving the repository a star!
