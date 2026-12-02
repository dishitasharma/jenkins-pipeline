"""Test suite for Jenkins Pipeline Template Library."""

import pytest
import tempfile
import os
from pathlib import Path


# ─── Registry tests ────────────────────────────────────────────────────────────

def test_registry_not_empty():
    from jenkins_pipeline_lib.core.registry import get_all_templates
    templates = get_all_templates()
    assert len(templates) >= 15


def test_get_template_by_id_valid():
    from jenkins_pipeline_lib.core.registry import get_template_by_id
    t = get_template_by_id("python-ci")
    assert t is not None
    assert t.name == "Python CI Pipeline"


def test_get_template_by_id_invalid():
    from jenkins_pipeline_lib.core.registry import get_template_by_id
    assert get_template_by_id("non-existent-xyz") is None


def test_get_all_categories():
    from jenkins_pipeline_lib.core.registry import get_all_categories
    cats = get_all_categories()
    assert "ci" in cats
    assert "deployment" in cats
    assert len(cats) >= 5


def test_templates_have_required_fields():
    from jenkins_pipeline_lib.core.registry import get_all_templates
    for t in get_all_templates():
        assert t.id, f"Template missing id"
        assert t.name, f"Template {t.id} missing name"
        assert t.description, f"Template {t.id} missing description"
        assert t.category, f"Template {t.id} missing category"
        assert t.complexity in ("simple", "moderate", "advanced")
        assert isinstance(t.parameters, dict)
        assert isinstance(t.tags, list)


# ─── Scorer tests ──────────────────────────────────────────────────────────────

def test_recommend_python_project():
    from jenkins_pipeline_lib.core.scorer import recommend_templates
    results = recommend_templates("Python Flask API", ["python", "flask"])
    assert len(results) > 0
    assert results[0]["id"] == "python-ci"


def test_recommend_docker_project():
    from jenkins_pipeline_lib.core.scorer import recommend_templates
    results = recommend_templates("containerized app", ["docker", "registry"])
    assert any(r["id"] == "docker-build-push" for r in results)


def test_recommend_returns_ranked():
    from jenkins_pipeline_lib.core.scorer import recommend_templates
    results = recommend_templates("kubernetes microservices deployment", ["k8s"])
    scores = [r["score"] for r in results]
    assert scores == sorted(scores, reverse=True)


def test_recommend_top_n():
    from jenkins_pipeline_lib.core.scorer import recommend_templates
    results = recommend_templates("anything", [], top_n=5)
    assert len(results) <= 5


def test_recommend_empty_input():
    from jenkins_pipeline_lib.core.scorer import recommend_templates
    results = recommend_templates("", [], top_n=3)
    assert isinstance(results, list)


# ─── Generator tests ───────────────────────────────────────────────────────────

def test_generate_creates_jenkinsfile():
    from jenkins_pipeline_lib.core.generator import generate_files
    with tempfile.TemporaryDirectory() as tmpdir:
        written = generate_files("python-ci", tmpdir)
        assert "Jenkinsfile" in written
        jf = Path(tmpdir) / "Jenkinsfile"
        assert jf.exists()
        content = jf.read_text()
        assert "pipeline" in content
        assert "stage" in content


def test_generate_with_param_override():
    from jenkins_pipeline_lib.core.generator import generate_files
    with tempfile.TemporaryDirectory() as tmpdir:
        written = generate_files("python-ci", tmpdir, {"PYTHON_VERSION": "3.12"})
        jf = Path(tmpdir) / "Jenkinsfile"
        content = jf.read_text()
        assert "3.12" in content


def test_generate_extra_files():
    from jenkins_pipeline_lib.core.generator import generate_files
    with tempfile.TemporaryDirectory() as tmpdir:
        written = generate_files("python-ci", tmpdir)
        assert "requirements.txt" in written
        assert "setup.py" in written


def test_generate_invalid_template():
    from jenkins_pipeline_lib.core.generator import generate_files
    with tempfile.TemporaryDirectory() as tmpdir:
        with pytest.raises(ValueError, match="not found"):
            generate_files("fake-template", tmpdir)


def test_generate_docker_dockerfile():
    from jenkins_pipeline_lib.core.generator import generate_files
    with tempfile.TemporaryDirectory() as tmpdir:
        written = generate_files("docker-build-push", tmpdir)
        assert "Dockerfile" in written


# ─── API tests ────────────────────────────────────────────────────────────────

@pytest.fixture
def client():
    from fastapi.testclient import TestClient
    from jenkins_pipeline_lib.api.app import app
    return TestClient(app)


def test_api_root(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "Jenkins" in r.json()["service"]


def test_api_list_templates(client):
    r = client.get("/templates")
    assert r.status_code == 200
    data = r.json()
    assert len(data) >= 15


def test_api_list_templates_filter_category(client):
    r = client.get("/templates?category=ci")
    assert r.status_code == 200
    for t in r.json():
        assert t["category"] == "ci"


def test_api_get_template(client):
    r = client.get("/templates/python-ci")
    assert r.status_code == 200
    data = r.json()
    assert data["id"] == "python-ci"
    assert "parameters" in data


def test_api_get_template_not_found(client):
    r = client.get("/templates/does-not-exist")
    assert r.status_code == 404


def test_api_get_jenkinsfile(client):
    r = client.get("/templates/python-ci/jenkinsfile")
    assert r.status_code == 200
    assert "pipeline" in r.text


def test_api_categories(client):
    r = client.get("/categories")
    assert r.status_code == 200
    cats = [c["name"] for c in r.json()]
    assert "ci" in cats


def test_api_recommend(client):
    r = client.post("/recommend", json={
        "description": "Python Django web app with Docker",
        "tags": ["python", "docker"],
        "top_n": 3
    })
    assert r.status_code == 200
    data = r.json()
    assert len(data["results"]) > 0
    assert data["results"][0]["rank"] == 1


def test_api_search(client):
    r = client.get("/search?q=docker")
    assert r.status_code == 200
    ids = [t["id"] for t in r.json()]
    assert "docker-build-push" in ids


def test_api_templates_by_category(client):
    r = client.get("/categories/ci/templates")
    assert r.status_code == 200
    assert len(r.json()) > 0

def test_python_ci_jenkinsfile_generates_junit_report(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files("python-ci", str(tmp_path))
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    assert "--junitxml=test-results/results.xml" in jenkinsfile
    assert "mkdir -p test-results" in jenkinsfile
    assert "junit 'test-results/*.xml'" in jenkinsfile


def test_python_ci_jenkinsfile_preserves_environment_variables(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files(
        "python-ci",
        str(tmp_path),
        {"PYTHON_VERSION": "3.12"},
    )
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    assert "PYTHON_VERSION = '3.12'" in jenkinsfile
    assert "${TEST_DIR}" in jenkinsfile
    assert "${COVERAGE_THRESHOLD}" in jenkinsfile
    assert '${env.NOTIFY_EMAIL}' in jenkinsfile

def test_microservices_pipeline_does_not_ignore_test_failures(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files("microservices-ci-cd", str(tmp_path))
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    assert "npm test || true" not in jenkinsfile
    assert "npm test" in jenkinsfile


def test_microservices_pipeline_handles_empty_services(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files("microservices-ci-cd", str(tmp_path))
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    assert "env.CHANGED_SERVICES" in jenkinsfile
    assert "services.isEmpty()" in jenkinsfile
    assert "Skipping build and tests." in jenkinsfile
    assert "Skipping image push." in jenkinsfile
    assert "Skipping deployment." in jenkinsfile

def test_security_scan_fails_on_high_severity_vulnerabilities(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files("security-scan", str(tmp_path))
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    assert "--exit-code 1" in jenkinsfile
    assert '--severity "${SEVERITY_THRESHOLD}"' in jenkinsfile


def test_security_scan_does_not_ignore_scanner_failures(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files("security-scan", str(tmp_path))
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    sast_stage = (
        jenkinsfile.split("stage('SAST Scan')", 1)[1]
        .split("stage('Container Scan')", 1)[0]
    )

    assert "semgrep scan" in sast_stage
    assert "|| true" not in sast_stage

def test_zap_scan_skips_when_target_is_empty(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files("security-scan", str(tmp_path))
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    zap_stage = (
        jenkinsfile.split("stage('OWASP ZAP Scan')", 1)[1]
        .split("stage('Publish Reports')", 1)[0]
    )

    assert "env.SCAN_TARGET?.trim()" in zap_stage
    assert "zap-baseline.py" in zap_stage
    assert "|| true" not in zap_stage
    assert "zap-report.html" in zap_stage

def test_security_scan_uses_separate_container_image_parameter(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files(
        "security-scan",
        str(tmp_path),
        {"CONTAINER_IMAGE": "myapp:latest"},
    )
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    assert "CONTAINER_IMAGE    = 'myapp:latest'" in jenkinsfile
    assert "env.CONTAINER_IMAGE?.trim()" in jenkinsfile
    assert '"${CONTAINER_IMAGE}"' in jenkinsfile
    assert "--error" in jenkinsfile

def test_performance_pipeline_generates_k6_results(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files("performance-test", str(tmp_path))
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    assert "k6 run" in jenkinsfile
    assert "results/results.json" in jenkinsfile


def test_performance_pipeline_generates_jmeter_results(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files(
        "performance-test",
        str(tmp_path),
        {"TEST_TOOL": "jmeter"},
    )
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    assert "jmeter -n" in jenkinsfile
    assert "results/results.jtl" in jenkinsfile
    assert "perfReport" in jenkinsfile
    assert "results/jmeter-report" in jenkinsfile


def test_performance_pipeline_generates_gatling_results(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files(
        "performance-test",
        str(tmp_path),
        {"TEST_TOOL": "gatling"},
    )
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    assert "gatling.sh" in jenkinsfile
    assert "results/gatling" in jenkinsfile
    assert "Gatling Performance Report" in jenkinsfile


def test_performance_pipeline_rejects_unsupported_tools(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files(
        "performance-test",
        str(tmp_path),
        {"TEST_TOOL": "unsupported"},
    )
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    assert "Unsupported performance testing tool" in jenkinsfile

def test_terraform_pipeline_handles_workspace_selection(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files("terraform-iac", str(tmp_path))
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    assert "terraform workspace list" in jenkinsfile
    assert "terraform workspace select" in jenkinsfile
    assert "terraform workspace new" in jenkinsfile


def test_terraform_pipeline_validates_variable_file(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files("terraform-iac", str(tmp_path))
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    assert "terraform fmt -check -recursive" in jenkinsfile
    assert 'if [ ! -f "${TF_VAR_FILE}" ]' in jenkinsfile
    assert "terraform validate" in jenkinsfile


def test_terraform_pipeline_generates_saved_plan(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files("terraform-iac", str(tmp_path))
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    assert "-input=false" in jenkinsfile
    assert '-var-file="${TF_VAR_FILE}"' in jenkinsfile
    assert "-out=tfplan" in jenkinsfile
    assert "terraform show -no-color tfplan" in jenkinsfile


def test_terraform_pipeline_uses_configured_aws_region(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files(
        "terraform-iac",
        str(tmp_path),
        {"AWS_REGION": "ap-south-1"},
    )
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    assert "AWS_REGION    = 'ap-south-1'" in jenkinsfile
    assert "TF_VAR_region = 'ap-south-1'" in jenkinsfile

def test_docker_pipeline_sanitizes_branch_names(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files("docker-build-push", str(tmp_path))
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    assert "replaceAll('/', '-')" in jenkinsfile
    assert "BUILD_NUMBER" in jenkinsfile


def test_docker_pipeline_uses_secure_registry_login(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files("docker-build-push", str(tmp_path))
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    push_stage = (
        jenkinsfile.split("stage('Push Image')", 1)[1]
        .split("stage(", 1)[0]
    )

    assert "--password-stdin" in push_stage
    assert "set +x" in push_stage
    assert "docker logout" in push_stage
    assert "echo $DOCKER_PASS" not in push_stage


def test_docker_pipeline_only_pushes_latest_from_main(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files("docker-build-push", str(tmp_path))
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    push_stage = (
        jenkinsfile.split("stage('Push Image')", 1)[1]
        .split("stage(", 1)[0]
    )

    assert 'if [ "\\$BRANCH_NAME" = "main" ]' in push_stage
    assert ':latest' in push_stage


def test_docker_pipeline_retains_security_scanning(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files("docker-build-push", str(tmp_path))
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    assert "trivy image" in jenkinsfile
    assert "--exit-code 1" in jenkinsfile
    assert "HIGH,CRITICAL" in jenkinsfile

def test_ansible_pipeline_uses_configurable_vault_credential(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files(
        "ansible-deploy",
        str(tmp_path),
        {"ANSIBLE_VAULT_CREDENTIAL": "my-vault-secret"},
    )
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    assert "ANSIBLE_VAULT_CREDENTIAL  = 'my-vault-secret'" in jenkinsfile
    assert 'credentialsId: "${ANSIBLE_VAULT_CREDENTIAL}"' in jenkinsfile


def test_ansible_pipeline_protects_vault_password_file(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files("ansible-deploy", str(tmp_path))
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    assert "umask 077" in jenkinsfile
    assert 'printf \'%s\' "\\$VAULT_PASS"' in jenkinsfile
    assert "trap 'rm -f .vault_pass' EXIT" in jenkinsfile


def test_ansible_pipeline_enables_host_key_checking(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files("ansible-deploy", str(tmp_path))
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    assert "ANSIBLE_HOST_KEY_CHECKING = 'True'" in jenkinsfile


def test_ansible_pipeline_preserves_validation_and_deployment_gates(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files("ansible-deploy", str(tmp_path))
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    assert "--syntax-check" in jenkinsfile
    assert "--check" in jenkinsfile
    assert "when { branch 'main' }" in jenkinsfile
    assert "--vault-password-file=.vault_pass" in jenkinsfile

def test_java_maven_pipeline_uses_configurable_sonar_server(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files(
        "java-maven-ci",
        str(tmp_path),
        {"SONAR_SERVER": "MySonarQube"},
    )
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    assert "SONAR_SERVER = 'MySonarQube'" in jenkinsfile
    assert "env.SONAR_SERVER?.trim()" in jenkinsfile
    assert 'withSonarQubeEnv("${SONAR_SERVER}")' in jenkinsfile


def test_java_maven_pipeline_skips_sonar_when_not_configured(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files("java-maven-ci", str(tmp_path))
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    assert "SONAR_SERVER = ''" in jenkinsfile
    assert "when { expression { return env.SONAR_SERVER?.trim() } }" in jenkinsfile


def test_java_maven_pipeline_configures_jacoco(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files("java-maven-ci", str(tmp_path))
    pom = Path(files["pom.xml"]).read_text()

    assert "jacoco-maven-plugin" in pom
    assert "prepare-agent" in pom
    assert "<goal>report</goal>" in pom


def test_java_maven_pipeline_generates_test_and_package_stages(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files("java-maven-ci", str(tmp_path))
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    assert "jdk  'JDK-17'" in jenkinsfile
    assert "maven 'Maven-3.9'" in jenkinsfile
    assert "mvn clean compile -B" in jenkinsfile
    assert "mvn test -B" in jenkinsfile
    assert "junit '**/target/surefire-reports/*.xml'" in jenkinsfile
    assert "mvn package -DskipTests -B" in jenkinsfile
    assert "archiveArtifacts artifacts: '**/target/*.jar'" in jenkinsfile

def test_java_gradle_pipeline_uses_configured_gradle_tool(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files(
        "java-gradle-ci",
        str(tmp_path),
        {"GRADLE_TOOL": "My-Gradle"},
    )
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    assert "gradle 'My-Gradle'" in jenkinsfile
    assert "gradle clean build" in jenkinsfile
    assert "./gradlew" not in jenkinsfile


def test_java_gradle_pipeline_generates_gradle_project_files(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files("java-gradle-ci", str(tmp_path))

    assert "build.gradle" in files
    assert "settings.gradle" in files
    assert "src/main/java/App.java" in files
    assert "src/test/java/AppTest.java" in files

    assert Path(files["build.gradle"]).exists()
    assert Path(files["settings.gradle"]).exists()


def test_java_gradle_pipeline_configures_junit5(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files("java-gradle-ci", str(tmp_path))
    build_gradle = Path(files["build.gradle"]).read_text()
    test_java = Path(files["src/test/java/AppTest.java"]).read_text()

    assert "junit-jupiter:5.10.2" in build_gradle
    assert "useJUnitPlatform()" in build_gradle
    assert "org.junit.jupiter.api.Test" in test_java
    assert "assertEquals(5, App.add(2, 3))" in test_java


def test_java_gradle_pipeline_preserves_test_reports_and_packaging(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files("java-gradle-ci", str(tmp_path))
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    assert "JDK-17" in jenkinsfile
    assert "GRADLE_OPTS" in jenkinsfile
    assert "build/test-results" in jenkinsfile
    assert "publishHTML" in jenkinsfile
    assert "when { branch 'main' }" in jenkinsfile
    assert "build/libs/*.jar" in jenkinsfile

def test_kubernetes_pipeline_generates_complete_helm_chart(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files("kubernetes-deploy", str(tmp_path))

    assert "helm/Chart.yaml" in files
    assert "helm/values.yaml" in files
    assert "helm/templates/deployment.yaml" in files
    assert "helm/templates/service.yaml" in files

    deployment = Path(files["helm/templates/deployment.yaml"]).read_text()
    service = Path(files["helm/templates/service.yaml"]).read_text()

    assert "kind: Deployment" in deployment
    assert "{{ .Release.Name }}" in deployment
    assert "{{ .Values.image.repository }}" in deployment
    assert "kind: Service" in service
    assert "{{ .Values.service.port }}" in service


def test_kubernetes_pipeline_uses_configurable_credentials_and_namespace(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files(
        "kubernetes-deploy",
        str(tmp_path),
        {
            "K8S_NAMESPACE": "staging",
            "KUBECONFIG_CREDENTIAL": "staging-kubeconfig",
        },
    )
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    assert "K8S_NAMESPACE   = 'staging'" in jenkinsfile
    assert "credentials('staging-kubeconfig')" in jenkinsfile


def test_kubernetes_pipeline_validates_and_deploys_with_helm(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files("kubernetes-deploy", str(tmp_path))
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    assert "helm lint" in jenkinsfile
    assert "helm template" in jenkinsfile
    assert "kubectl apply --dry-run=client -f -" in jenkinsfile
    assert "helm upgrade --install" in jenkinsfile
    assert "--create-namespace" in jenkinsfile
    assert "--wait" in jenkinsfile
    assert "env.BUILD_NUMBER" in jenkinsfile
    assert "kubectl rollout status" in jenkinsfile


def test_kubernetes_pipeline_rolls_back_only_existing_releases(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files("kubernetes-deploy", str(tmp_path))
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    assert "returnStatus: true" in jenkinsfile
    assert "HELM_RELEASE_PREEXISTED" in jenkinsfile
    assert "if (env.HELM_RELEASE_PREEXISTED == 'true')" in jenkinsfile
    assert "helm rollback" in jenkinsfile
    assert "No previous Helm release exists. Skipping rollback." in jenkinsfile

def test_multibranch_pipeline_uses_configurable_commands(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files(
        "multi-branch-pipeline",
        str(tmp_path),
        {
            "BUILD_COMMAND": "npm run build",
            "TEST_COMMAND": "npm test",
            "STAGING_DEPLOY_COMMAND": "npm run deploy:staging",
        },
    )
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    assert "BUILD_COMMAND = 'npm run build'" in jenkinsfile
    assert "TEST_COMMAND = 'npm test'" in jenkinsfile
    assert "npm run deploy:staging" in jenkinsfile


def test_multibranch_pipeline_restricts_integration_tests(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files("multi-branch-pipeline", str(tmp_path))
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    assert "anyOf" in jenkinsfile
    assert "branch \"${DEVELOP_BRANCH}\"" in jenkinsfile
    assert "branch \"${MAIN_BRANCH}\"" in jenkinsfile
    assert "INTEGRATION_TEST_COMMAND" in jenkinsfile


def test_multibranch_pipeline_restricts_deployments_by_branch(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files("multi-branch-pipeline", str(tmp_path))
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    assert "stage('Deploy to Staging')" in jenkinsfile
    assert "branch \"${DEVELOP_BRANCH}\"" in jenkinsfile
    assert "stage('Deploy to Production')" in jenkinsfile
    assert "branch \"${MAIN_BRANCH}\"" in jenkinsfile
    assert "input message: 'Deploy to Production?'" in jenkinsfile


def test_multibranch_pipeline_can_disable_production_deployment(tmp_path):
    from pathlib import Path
    from jenkins_pipeline_lib.core.generator import generate_files

    files = generate_files(
        "multi-branch-pipeline",
        str(tmp_path),
        {"DEPLOY_ON_MAIN": "false"},
    )
    jenkinsfile = Path(files["Jenkinsfile"]).read_text()

    assert "DEPLOY_ON_MAIN = 'false'" in jenkinsfile
    assert "expression { env.DEPLOY_ON_MAIN == 'true' }" in jenkinsfile