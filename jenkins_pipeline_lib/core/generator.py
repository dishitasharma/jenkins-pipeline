"""Generates Jenkinsfile and supporting project files from templates."""

import os
from pathlib import Path
from typing import Dict, Optional
from jenkins_pipeline_lib.core.registry import get_template_by_id, TemplateMetadata

# ──────────────────────────────────────────────
#  Raw Jenkinsfile templates
# ──────────────────────────────────────────────

JENKINSFILES: Dict[str, str] = {

"python-ci": '''\
pipeline {{
    agent any

    environment {{
        PYTHON_VERSION = '{PYTHON_VERSION}'
        TEST_DIR       = '{TEST_DIR}'
        COVERAGE_THRESHOLD = '{COVERAGE_THRESHOLD}'
    }}

    stages {{
        stage('Checkout') {{
            steps {{
                checkout scm
            }}
        }}

        stage('Setup Python') {{
            steps {{
                sh """
                    python${{PYTHON_VERSION}} -m venv venv
                    . venv/bin/activate
                    pip install --upgrade pip
                    pip install -r requirements.txt
                    pip install flake8 pytest pytest-cov
                """
            }}
        }}

        stage('Lint') {{
            steps {{
                sh '. venv/bin/activate && flake8 . --max-line-length=120 --exclude=venv'
            }}
        }}

        stage('Test') {{
            steps {{
                sh """
                    . venv/bin/activate
                    mkdir -p test-results
                    pytest ${{TEST_DIR}} --cov=. --cov-report=xml --junitxml=test-results/results.xml --cov-fail-under=${{COVERAGE_THRESHOLD}} -v
                """
            }}
            post {{
                always {{
                    junit 'test-results/*.xml'
                    publishCoverage adapters: [coberturaAdapter('coverage.xml')]
                }}
            }}
        }}

        stage('Package') {{
            when {{ branch 'main' }}
            steps {{
                sh '. venv/bin/activate && python setup.py sdist bdist_wheel'
            }}
        }}
    }}

    post {{
        always {{
            cleanWs()
        }}
        failure {{
            mail to: "${{env.NOTIFY_EMAIL}}",
                 subject: "FAILED: ${{env.JOB_NAME}} [${{env.BUILD_NUMBER}}]",
                 body: "Check console: ${{env.BUILD_URL}}"
        }}
    }}
}}
''',

"nodejs-ci": '''\
pipeline {{
    agent any

    tools {{
        nodejs 'NodeJS-{NODE_VERSION}'
    }}

    environment {{
        NODE_VERSION   = '{NODE_VERSION}'
        PACKAGE_MANAGER = '{PACKAGE_MANAGER}'
    }}

    stages {{
        stage('Checkout') {{
            steps {{ checkout scm }}
        }}

        stage('Install Dependencies') {{
            steps {{
                sh """
                    if [ "$PACKAGE_MANAGER" = "npm" ]; then
                        npm install
                    elif [ "$PACKAGE_MANAGER" = "yarn" ]; then
                        yarn install
                    elif [ "$PACKAGE_MANAGER" = "pnpm" ]; then
                        pnpm install
                    else
                        echo "Unsupported package manager: $PACKAGE_MANAGER"
                        exit 1
                    fi
                """
            }}
        }}

        stage('Lint') {{
            steps {{
                sh '${{PACKAGE_MANAGER}} run lint'
            }}
        }}

        stage('Test') {{
            steps {{
                sh '${{PACKAGE_MANAGER}} run test -- --coverage --reporters=junit'
            }}
            post {{
                always {{
                    junit 'test-results/junit.xml'
                    publishHTML([allowMissing: false, alwaysLinkToLastBuild: true,
                                 keepAll: true, reportDir: 'coverage',
                                 reportFiles: 'index.html', reportName: 'Coverage Report'])
                }}
            }}
        }}

        stage('Build') {{
            steps {{
                sh '{BUILD_CMD}'
            }}
        }}

        stage('Archive') {{
            when {{ branch 'main' }}
            steps {{
                archiveArtifacts artifacts: 'dist/**', fingerprint: true
            }}
        }}
    }}

    post {{
        always {{ cleanWs() }}
    }}
}}
''',

"java-maven-ci": '''\
pipeline {{
    agent any

    tools {{
        jdk  'JDK-{JAVA_VERSION}'
        maven 'Maven-3.9'
    }}

    environment {{
        JAVA_VERSION = '{JAVA_VERSION}'
        MAVEN_OPTS   = '{MAVEN_OPTS}'
        SONAR_SERVER = '{SONAR_SERVER}'
    }}

    stages {{
        stage('Checkout') {{
            steps {{ checkout scm }}
        }}

        stage('Compile') {{
            steps {{ sh 'mvn clean compile -B' }}
        }}

        stage('Test') {{
            steps {{ sh 'mvn test -B' }}
            post {{
                always {{
                    junit '**/target/surefire-reports/*.xml'
                    jacoco execPattern: '**/target/jacoco.exec'
                }}
            }}
        }}

        stage('SonarQube Analysis') {{
            when {{ expression {{ return env.SONAR_SERVER?.trim() }} }}
            steps {{
                withSonarQubeEnv("${{SONAR_SERVER}}") {{
                    sh 'mvn sonar:sonar -B'
                }}
            }}
        }}

        stage('Package') {{
            steps {{ sh 'mvn package -DskipTests -B' }}
            post {{
                success {{
                    archiveArtifacts artifacts: '**/target/*.jar', fingerprint: true
                }}
            }}
        }}
    }}

    post {{
        always {{ cleanWs() }}
    }}
}}
''',

"java-gradle-ci": '''\
pipeline {{
    agent any

    tools {{
        jdk 'JDK-{JAVA_VERSION}'
        gradle '{GRADLE_TOOL}'
    }}

    environment {{
        GRADLE_OPTS = '{GRADLE_OPTS}'
    }}

    stages {{
        stage('Checkout') {{
            steps {{ checkout scm }}
        }}

        stage('Build & Test') {{
            steps {{
                sh 'gradle clean build ${{GRADLE_OPTS}}'
            }}
            post {{
                always {{
                    junit '**/build/test-results/**/*.xml'
                    publishHTML([reportDir: 'build/reports/tests/test',
                                 reportFiles: 'index.html', reportName: 'Test Report'])
                }}
            }}
        }}

        stage('Package') {{
            when {{ branch 'main' }}
            steps {{
                sh 'gradle jar ${{GRADLE_OPTS}}'
                archiveArtifacts artifacts: 'build/libs/*.jar', fingerprint: true
            }}
        }}
    }}

    post {{
        always {{ cleanWs() }}
    }}
}}
''',

"docker-build-push": '''\
pipeline {{
    agent any

    environment {{
        DOCKER_REGISTRY    = '{DOCKER_REGISTRY}'
        IMAGE_NAME         = '{IMAGE_NAME}'
        DOCKERFILE_PATH    = '{DOCKERFILE_PATH}'
        IMAGE_TAG          = "${{env.BRANCH_NAME.replaceAll('/', '-')}}-${{env.BUILD_NUMBER}}"
        FULL_IMAGE         = "${{DOCKER_REGISTRY}}/${{IMAGE_NAME}}:${{IMAGE_TAG}}"
    }}

    stages {{
        stage('Checkout') {{
            steps {{ checkout scm }}
        }}

        stage('Build Image') {{
            steps {{
                sh "docker build -f ${{DOCKERFILE_PATH}} -t ${{FULL_IMAGE}} ."
            }}
        }}

        stage('Security Scan') {{
            steps {{
                sh "trivy image --exit-code 1 --severity HIGH,CRITICAL ${{FULL_IMAGE}}"
            }}
        }}

        stage('Push Image') {{
            when {{ anyOf {{ branch 'main'; branch 'develop' }} }}
            steps {{
                withCredentials([usernamePassword(
                    credentialsId: 'docker-registry-creds',
                    usernameVariable: 'DOCKER_USER',
                    passwordVariable: 'DOCKER_PASS'
                )]) {{
                    sh """
                        set +x

                        printf '%s' "\\$DOCKER_PASS" | docker login "\\$DOCKER_REGISTRY" \
                            -u "\\$DOCKER_USER" --password-stdin

                        docker push "${{FULL_IMAGE}}"

                        if [ "\\$BRANCH_NAME" = "main" ]; then
                            docker tag "${{FULL_IMAGE}}" \
                                "${{DOCKER_REGISTRY}}/${{IMAGE_NAME}}:latest"

                            docker push "${{DOCKER_REGISTRY}}/${{IMAGE_NAME}}:latest"
                        fi

                        docker logout "\\$DOCKER_REGISTRY" || true
                    """
                }}
            }}
        }}
    }}

    post {{
        always {{
            sh "docker rmi ${{FULL_IMAGE}} || true"
            cleanWs()
        }}
    }}
}}
''',

"kubernetes-deploy": '''\
pipeline {{
    agent any

    environment {{
        K8S_NAMESPACE   = '{K8S_NAMESPACE}'
        DEPLOYMENT_NAME = '{DEPLOYMENT_NAME}'
        HELM_CHART_PATH = '{HELM_CHART_PATH}'
        KUBECONFIG      = credentials('{KUBECONFIG_CREDENTIAL}')
    }}

    stages {{
        stage('Checkout') {{
            steps {{ checkout scm }}
        }}

        stage('Validate Manifests') {{
            steps {{
                sh (
                    "helm lint \"${{HELM_CHART_PATH}}\"\n"
                    "\n"
                    "helm template \"${{DEPLOYMENT_NAME}}\" \"${{HELM_CHART_PATH}}\" "
                    "--namespace \"${{K8S_NAMESPACE}}\" "
                    "| kubectl apply --dry-run=client -f -"
                )
            }}
        }}

        stage('Deploy') {{
            steps {{
                script {{
                    def releaseExists = sh(
                        script: 'helm status "$DEPLOYMENT_NAME" --namespace "$K8S_NAMESPACE" >/dev/null 2>&1',
                        returnStatus: true
                    ) == 0

                    env.HELM_RELEASE_PREEXISTED = releaseExists ? 'true' : 'false'
                }}

                sh """
                    helm upgrade --install "${{DEPLOYMENT_NAME}}" "${{HELM_CHART_PATH}}" \\
                        --namespace "${{K8S_NAMESPACE}}" \\
                        --create-namespace \\
                        --wait \\
                        --timeout=5m \\
                        --set image.tag="${{env.BUILD_NUMBER}}"
                """
            }}
        }}
        stage('Verify Rollout') {{
            steps {{
                sh "kubectl rollout status deployment/${{DEPLOYMENT_NAME}} -n ${{K8S_NAMESPACE}} --timeout=3m"
            }}
        }}
    }}

    post {{
        failure {{
            script {{
                if (env.HELM_RELEASE_PREEXISTED == 'true') {{
                    sh """
                        helm rollback "${{DEPLOYMENT_NAME}}" \\
                            --namespace "${{K8S_NAMESPACE}}" || true
                    """
                }} else {{
                    echo 'No previous Helm release exists. Skipping rollback.'
                }}
            }}
        }}
        always {{ cleanWs() }}
    }}
}}
''',

"terraform-iac": '''\
pipeline {{
    agent any

    environment {{
        TF_WORKSPACE  = '{TF_WORKSPACE}'
        TF_VAR_FILE   = '{TF_VAR_FILE}'
        AWS_REGION    = '{AWS_REGION}'
        TF_VAR_region = '{AWS_REGION}'
    }}

    stages {{
        stage('Checkout') {{
            steps {{ checkout scm }}
        }}

        stage('Terraform Init') {{
            steps {{
                sh 'terraform init -input=false'

                sh """
                    if terraform workspace list -no-color | sed 's/^[* ]*//' | grep -Fxq "${{TF_WORKSPACE}}"; then
                        terraform workspace select "${{TF_WORKSPACE}}"
                    else
                        terraform workspace new "${{TF_WORKSPACE}}"
                    fi
                """
            }}
        }}

        stage('Terraform Validate') {{
            steps {{
                sh """
                    terraform fmt -check -recursive

                    if [ ! -f "${{TF_VAR_FILE}}" ]; then
                        echo "ERROR: Terraform variable file not found: ${{TF_VAR_FILE}}"
                        exit 1
                    fi

                    terraform validate
                """
            }}
        }}

        stage('Terraform Plan') {{
            steps {{
                sh """
                    terraform plan \
                        -input=false \
                        -var-file="${{TF_VAR_FILE}}" \
                        -out=tfplan

                    terraform show -no-color tfplan
                """
            }}
        }}

        stage('Approval') {{
            when {{ branch 'main' }}
            steps {{
                input message: 'Apply Terraform changes?', ok: 'Apply'
            }}
        }}

        stage('Terraform Apply') {{
            when {{ branch 'main' }}
            steps {{
                sh 'terraform apply -auto-approve tfplan'
            }}
        }}
    }}

    post {{
        always {{ cleanWs() }}
    }}
}}
''',

"ansible-deploy": '''\
pipeline {{
    agent any

    environment {{
        ANSIBLE_PLAYBOOK          = '{ANSIBLE_PLAYBOOK}'
        INVENTORY_FILE            = '{INVENTORY_FILE}'
        ANSIBLE_VAULT_CREDENTIAL  = '{ANSIBLE_VAULT_CREDENTIAL}'
        ANSIBLE_FORCE_COLOR       = '1'
        ANSIBLE_HOST_KEY_CHECKING = 'True'
    }}

    stages {{
        stage('Checkout') {{
            steps {{ checkout scm }}
        }}

        stage('Syntax Check') {{
            steps {{
                sh "ansible-playbook ${{ANSIBLE_PLAYBOOK}} --syntax-check -i ${{INVENTORY_FILE}}"
            }}
        }}

        stage('Dry Run') {{
            steps {{
                sh "ansible-playbook ${{ANSIBLE_PLAYBOOK}} --check -i ${{INVENTORY_FILE}}"
            }}
        }}

        stage('Deploy') {{
            when {{ branch 'main' }}
            steps {{
                withCredentials([string(
                    credentialsId: "${{ANSIBLE_VAULT_CREDENTIAL}}",
                    variable: 'VAULT_PASS'
                )]) {{
                    sh """
                        set +x
                        umask 077

                        printf '%s' "\\$VAULT_PASS" > .vault_pass

                        trap 'rm -f .vault_pass' EXIT

                        ansible-playbook "${{ANSIBLE_PLAYBOOK}}" \
                            -i "${{INVENTORY_FILE}}" \
                            --vault-password-file=.vault_pass
                    """
                }}
            }}
        }}
    }}

    post {{
        always {{
            sh 'rm -f .vault_pass || true'
            cleanWs()
        }}
    }}
}}
''',

"microservices-ci-cd": '''\
pipeline {{
    agent any

    environment {{
        SERVICES_DIR    = '{SERVICES_DIR}'
        DOCKER_REGISTRY = '{DOCKER_REGISTRY}'
        K8S_NAMESPACE   = '{K8S_NAMESPACE}'
    }}

    stages {{
        stage('Checkout') {{
            steps {{ checkout scm }}
        }}

        stage('Detect Changed Services') {{
            steps {{
                script {{
                    def hasParent = sh(
                        script: 'git rev-parse --verify HEAD^',
                        returnStatus: true
                    ) == 0

                    def changedFiles = hasParent
                        ? sh(
                            script: 'git diff --name-only HEAD^ HEAD',
                            returnStdout: true
                        ).trim().readLines()
                        : sh(
                            script: "find ${{SERVICES_DIR}} -mindepth 1 -maxdepth 1 -type d",
                            returnStdout: true
                        ).trim().readLines()

                    env.CHANGED_SERVICES = changedFiles
                        .findAll {{ it.startsWith(SERVICES_DIR) }}
                        .collect {{ it.substring(SERVICES_DIR.length()).tokenize('/')[0] }}
                        .findAll {{ it }}
                        .unique()
                        .join(',')

                    echo "Changed services: ${{env.CHANGED_SERVICES}}"
                }}
            }}
        }}

        stage('Build & Test Services') {{
            steps {{
                script {{
                    def services = env.CHANGED_SERVICES
                        ? env.CHANGED_SERVICES.split(',')
                        : []

                    if (services.isEmpty()) {{
                        echo 'No services changed. Skipping build and tests.'
                    }} else {{
                        services.each {{ svc ->
                            dir("${{SERVICES_DIR}}/${{svc}}") {{
                                sh "docker build -t ${{DOCKER_REGISTRY}}/${{svc}}:${{env.BUILD_NUMBER}} ."
                                sh "docker run --rm ${{DOCKER_REGISTRY}}/${{svc}}:${{env.BUILD_NUMBER}} npm test"
                            }}
                        }}
                    }}
                }}
            }}
        }}

        stage('Push Images') {{
            when {{ branch 'main' }}
            steps {{
                script {{
                    def services = env.CHANGED_SERVICES
                        ? env.CHANGED_SERVICES.split(',')
                        : []

                    if (services.isEmpty()) {{
                        echo 'No services changed. Skipping image push.'
                    }} else {{
                        services.each {{ svc ->
                            sh "docker push ${{DOCKER_REGISTRY}}/${{svc}}:${{env.BUILD_NUMBER}}"
                        }}
                    }}
                }}
            }}
        }}

        stage('Deploy to K8s') {{
            when {{ branch 'main' }}
            steps {{
                script {{
                    def services = env.CHANGED_SERVICES
                        ? env.CHANGED_SERVICES.split(',')
                        : []

                    if (services.isEmpty()) {{
                        echo 'No services changed. Skipping deployment.'
                    }} else {{
                        services.each {{ svc ->
                            sh """
                                kubectl set image deployment/${{svc}} \\
                                    ${{svc}}=${{DOCKER_REGISTRY}}/${{svc}}:${{env.BUILD_NUMBER}} \\
                                    -n ${{K8S_NAMESPACE}}
                            """
                        }}
                    }}
                }}
            }}
        }}
    }}
    post {{
        always {{ cleanWs() }}
    }}
}}
''',

"static-site-deploy": '''\
pipeline {{
    agent any

    environment {{
        BUILD_CMD            = '{BUILD_CMD}'
        BUILD_DIR            = '{BUILD_DIR}'
        S3_BUCKET            = '{S3_BUCKET}'
        CDN_DISTRIBUTION_ID  = '{CDN_DISTRIBUTION_ID}'
    }}

    stages {{
        stage('Checkout') {{
            steps {{ checkout scm }}
        }}

        stage('Install') {{
            steps {{
                sh 'npm install'
            }}
        }}

        stage('Build') {{
            steps {{ sh '${{BUILD_CMD}}' }}
        }}

        stage('Deploy to S3') {{
            when {{ branch 'main' }}
            steps {{
                withCredentials([[
                    $class: 'AmazonWebServicesCredentialsBinding',
                    credentialsId: 'aws-credentials'
                ]]) {{
                    sh """
                        aws s3 sync ${{BUILD_DIR}} s3://${{S3_BUCKET}} --delete
                        aws cloudfront create-invalidation \\
                            --distribution-id ${{CDN_DISTRIBUTION_ID}} \\
                            --paths "/*"
                    """
                }}
            }}
        }}
    }}

    post {{
        always {{ cleanWs() }}
    }}
}}
''',

"database-migration": '''\
pipeline {{
    agent any

    environment {{
        DB_URL        = '{DB_URL}'
        MIGRATION_DIR = '{MIGRATION_DIR}'
        TOOL          = '{MIGRATION_TOOL}'
    }}

    stages {{
        stage('Checkout') {{
            steps {{ checkout scm }}
        }}

        stage('Validate Migrations') {{
            steps {{
                sh "${{TOOL}} validate -url=${{DB_URL}} -locations=filesystem:${{MIGRATION_DIR}}"
            }}
        }}

        stage('Migration Info') {{
            steps {{
                sh "${{TOOL}} info -url=${{DB_URL}} -locations=filesystem:${{MIGRATION_DIR}}"
            }}
        }}

        stage('Run Migrations') {{
            when {{ branch 'main' }}
            steps {{
                input message: 'Proceed with database migration?', ok: 'Migrate'

                withCredentials([usernamePassword(
                    credentialsId: 'db-credentials',
                    usernameVariable: 'DB_USER',
                    passwordVariable: 'DB_PASS'
                )]) {{
                    sh(script: 'export FLYWAY_URL="$DB_URL"; export FLYWAY_USER="$DB_USER"; export FLYWAY_PASSWORD="$DB_PASS"; "$TOOL" migrate -locations="filesystem:$MIGRATION_DIR"')
                }}
            }}
        }}
    }}

    post {{
        always {{ cleanWs() }}
    }}
}}
''',

"security-scan": '''\
pipeline {{
    agent any

    environment {{
        SCAN_TARGET        = '{SCAN_TARGET}'
        CONTAINER_IMAGE    = '{CONTAINER_IMAGE}'
        SEVERITY_THRESHOLD = '{SEVERITY_THRESHOLD}'
        REPORT_FORMAT      = '{REPORT_FORMAT}'
    }}

    stages {{
        stage('Checkout') {{
            steps {{ checkout scm }}
        }}

        stage('Dependency Scan') {{
            steps {{
                sh """
                    trivy fs \
                        --exit-code 1 \
                        --severity "${{SEVERITY_THRESHOLD}}" \
                        --format "${{REPORT_FORMAT}}" \
                        --output "dep-report.${{REPORT_FORMAT}}" \
                        .
                """
            }}
        }}

        stage('SAST Scan') {{
            steps {{
                sh """
                    semgrep scan \
                        --config=auto \
                        --error \
                        --json \
                        --output=sast-report.json \
                        .
                """
            }}
        }}

        stage('Container Scan') {{
            when {{
                expression {{ return env.CONTAINER_IMAGE?.trim() }}
            }}
            steps {{
                sh """
                    trivy image \
                        --exit-code 1 \
                        --severity "${{SEVERITY_THRESHOLD}}" \
                        "${{CONTAINER_IMAGE}}"
                """
            }}
        }}

        stage('OWASP ZAP Scan') {{
            when {{
                expression {{ return env.SCAN_TARGET?.trim() }}
            }}
            steps {{
                sh """
                    docker run --rm \
                        -v "${{WORKSPACE}}:/zap/wrk" \
                        ghcr.io/zaproxy/zaproxy:stable \
                        zap-baseline.py \
                        -t "${{SCAN_TARGET}}" \
                        -r zap-report.html
                """
            }}
        }}

        stage('Publish Reports') {{
            steps {{
                publishHTML([allowMissing: true, reportDir: '.', reportFiles: 'zap-report.html',
                             reportName: 'ZAP Security Report'])
                archiveArtifacts artifacts: '*-report.*', fingerprint: true
            }}
        }}
    }}

    post {{
        always {{ cleanWs() }}
    }}
}}
''',

"release-management": '''\
pipeline {{
    agent any

    environment {{
        VERSION_STRATEGY = '{VERSION_STRATEGY}'
        CHANGELOG_FILE   = '{CHANGELOG_FILE}'
        GIT_CREDENTIAL   = '{GIT_CREDENTIAL}'
    }}

    stages {{
        stage('Checkout') {{
            steps {{
                checkout scm
                sh 'git fetch --tags'
            }}
        }}

        stage('Determine Version') {{
            steps {{
                script {{
                    def latestTag = sh(
                        script: "git describe --tags --abbrev=0 2>/dev/null || echo v0.0.0",
                        returnStdout: true
                    ).trim()

                    def version = latestTag.replaceFirst(/^v/, '')
                    def parts = version.tokenize('.')

                    if (parts.size() != 3 || !parts.every {{ it ==~ /\\d+/ }}) {{
                        error("Invalid semantic version tag: ${{latestTag}}")
                    }}

                    int major = parts[0].toInteger()
                    int minor = parts[1].toInteger()
                    int patch = parts[2].toInteger()

                    switch (VERSION_STRATEGY) {{
                        case 'major':
                            major++
                            minor = 0
                            patch = 0
                            break
                        case 'minor':
                            minor++
                            patch = 0
                            break
                        case 'patch':
                        case 'semver':
                            patch++
                            break
                        default:
                            error("Unsupported version strategy: ${{VERSION_STRATEGY}}")
                    }}

                    env.NEW_VERSION = "v${{major}}.${{minor}}.${{patch}}"
                    echo "Next release version: ${{env.NEW_VERSION}}"
                }}
            }}
        }}

        stage('Generate Changelog') {{
            steps {{
                sh """
                    if LAST_TAG=$(git describe --tags --abbrev=0 2>/dev/null); then
                        echo "Generating changelog since $LAST_TAG"
                        git log "$LAST_TAG"..HEAD --oneline > /tmp/new_changes.txt
                    else
                        echo "No previous tags found. Generating initial changelog."
                        git log HEAD --oneline > /tmp/new_changes.txt
                    fi

                    if [ ! -s /tmp/new_changes.txt ]; then
                        echo "No new commits to include in changelog."
                    fi

                    touch "${{CHANGELOG_FILE}}"
                    cat /tmp/new_changes.txt >> "${{CHANGELOG_FILE}}"
                """
            }}
        }}

        stage('Create Release') {{
            when {{ branch 'main' }}
            steps {{
                withCredentials([string(
                    credentialsId: '${{GIT_CREDENTIAL}}',
                    variable: 'GH_TOKEN'
                )]) {{
                    sh """
                        set +x

                        export GH_TOKEN="$GH_TOKEN"

                        gh auth setup-git

                        git config user.email 'jenkins@ci.local'
                        git config user.name 'Jenkins'

                        git tag -a "${{env.NEW_VERSION}}" -m "Release ${{env.NEW_VERSION}}"

                        git push origin "${{env.NEW_VERSION}}"

                        gh release create "${{env.NEW_VERSION}}" \
                            --notes-file /tmp/new_changes.txt
                    """
                }}
            }}
        }}
    }}

    post {{
        always {{ cleanWs() }}
    }}
}}
''',

"multi-branch-pipeline": '''\
pipeline {{
    agent any

    environment {{
        MAIN_BRANCH = '{MAIN_BRANCH}'
        DEVELOP_BRANCH = '{DEVELOP_BRANCH}'
        DEPLOY_ON_MAIN = '{DEPLOY_ON_MAIN}'

        BUILD_COMMAND = '{BUILD_COMMAND}'
        TEST_COMMAND = '{TEST_COMMAND}'
        INTEGRATION_TEST_COMMAND = '{INTEGRATION_TEST_COMMAND}'
        STAGING_DEPLOY_COMMAND = '{STAGING_DEPLOY_COMMAND}'
        PRODUCTION_DEPLOY_COMMAND = '{PRODUCTION_DEPLOY_COMMAND}'
    }}

    stages {{
        stage('Checkout') {{
            steps {{
                checkout scm
            }}
        }}

        stage('Build') {{
            steps {{
                sh(script: env.BUILD_COMMAND)
            }}
        }}

        stage('Unit Tests') {{
            steps {{
                sh(script: env.TEST_COMMAND)
            }}
        }}

        stage('Integration Tests') {{
            when {{
                anyOf {{
                    branch "${{DEVELOP_BRANCH}}"
                    branch "${{MAIN_BRANCH}}"
                }}
            }}
            steps {{
                sh(script: env.INTEGRATION_TEST_COMMAND)
            }}
        }}

        stage('Deploy to Staging') {{
            when {{
                branch "${{DEVELOP_BRANCH}}"
            }}
            steps {{
                sh(script: env.STAGING_DEPLOY_COMMAND)
            }}
        }}

        stage('Deploy to Production') {{
            when {{
                allOf {{
                    branch "${{MAIN_BRANCH}}"
                    expression {{ env.DEPLOY_ON_MAIN == 'true' }}
                }}
            }}
            steps {{
                input message: 'Deploy to Production?', ok: 'Deploy'
                sh(script: env.PRODUCTION_DEPLOY_COMMAND)
            }}
        }}
    }}

    post {{
        always {{
            cleanWs()
        }}
        success {{
            echo "Pipeline succeeded on ${{env.BRANCH_NAME}}"
        }}
        failure {{
            echo "Pipeline failed on ${{env.BRANCH_NAME}}"
        }}
    }}
}}
''',

"performance-test": '''\
pipeline {{
    agent any

    environment {{
        TEST_TOOL     = '{TEST_TOOL}'
        SCRIPT_PATH   = '{SCRIPT_PATH}'
        VIRTUAL_USERS = '{VIRTUAL_USERS}'
        DURATION      = '{DURATION}'
    }}

    stages {{
        stage('Checkout') {{
            steps {{ checkout scm }}
        }}

        stage('Run Performance Tests') {{
            steps {{
                script {{
                    if (env.TEST_TOOL == 'k6') {{
                        sh """
                            mkdir -p results
                            k6 run \
                                --vus "${{VIRTUAL_USERS}}" \
                                --duration "${{DURATION}}" \
                                --out json=results/results.json \
                                "${{SCRIPT_PATH}}"
                        """
                    }} else if (env.TEST_TOOL == 'jmeter') {{
                        sh """
                            mkdir -p results
                            jmeter -n \
                                -t "${{SCRIPT_PATH}}" \
                                -l results/results.jtl \
                                -e -o results/jmeter-report
                        """
                    }} else if (env.TEST_TOOL == 'gatling') {{
                        sh """
                            gatling.sh \
                                -sf "${{SCRIPT_PATH}}" \
                                -rd "Performance Test" \
                                -rf results/gatling
                        """
                    }} else {{
                        error("Unsupported performance testing tool: ${{env.TEST_TOOL}}")
                    }}
                }}
            }}
        }}

        stage('Publish Results') {{
            steps {{
                script {{
                    if (env.TEST_TOOL == 'k6') {{
                        archiveArtifacts(
                            artifacts: 'results/results.json',
                            fingerprint: true
                        )
                    }} else if (env.TEST_TOOL == 'jmeter') {{
                        perfReport sourceDataFiles: 'results/results.jtl'

                        publishHTML([
                            allowMissing: false,
                            reportDir: 'results/jmeter-report',
                            reportFiles: 'index.html',
                            reportName: 'JMeter Performance Report'
                        ])

                        archiveArtifacts(
                            artifacts: 'results/results.jtl',
                            fingerprint: true
                        )
                    }} else if (env.TEST_TOOL == 'gatling') {{
                        publishHTML([
                            allowMissing: false,
                            reportDir: 'results/gatling',
                            reportFiles: 'index.html',
                            reportName: 'Gatling Performance Report'
                        ])

                        archiveArtifacts(
                            artifacts: 'results/gatling/**',
                            fingerprint: true
                        )
                    }}
                }}
            }}
        }}
    }}

    post {{
        always {{
            archiveArtifacts artifacts: 'results.*', fingerprint: true
            cleanWs()
        }}
    }}
}}
''',
}


EXTRA_FILES: Dict[str, Dict[str, str]] = {
    "python-ci": {
        "requirements.txt": "# Add your project dependencies here\nflask\nrequests\n",
        "setup.py": (
            "from setuptools import setup, find_packages\n\n"
            "setup(\n    name='my-python-app',\n    version='1.0.0',\n"
            "    packages=find_packages(),\n)\n"
        ),
        ".flake8": "[flake8]\nmax-line-length = 120\nexclude = venv, .git, __pycache__\n",
        "tests/__init__.py": "",
        "tests/test_sample.py": (
            "def test_sample():\n    assert 1 + 1 == 2\n"
        ),
    },
    "nodejs-ci": {
        "package.json": (
            '{\n'
            '  "name": "my-node-app",\n'
            '  "version": "1.0.0",\n'
            '  "scripts": {\n'
            '    "build": "echo build",\n'
            '    "test": "jest --coverage",\n'
            '    "lint": "eslint ."\n'
            '  },\n'
            '  "devDependencies": {\n'
            '    "eslint": "^8.57.1",\n'
            '    "jest": "^29.7.0",\n'
            '    "jest-junit": "^16.0.0"\n'
            '  },\n'
            '  "jest": {\n'
            '    "reporters": [\n'
            '      "default",\n'
            '      ["jest-junit", {\n'
            '        "outputDirectory": "test-results",\n'
            '        "outputName": "junit.xml"\n'
            '      }]\n'
            '    ]\n'
            '  }\n'
            '}\n'
        ),
        ".eslintrc.json": (
            '{\n'
            '  "extends": "eslint:recommended",\n'
            '  "env": {\n'
            '    "node": true,\n'
            '    "es2020": true,\n'
            '    "jest": true\n'
            '  }\n'
            '}\n'
        ),
        "index.js": (
            "function add(a, b) { return a + b; }\n"
            "module.exports = { add };\n"
        ),
        "tests/sample.test.js": (
            "const { add } = require('../index');\n\n"
            "test('adds two numbers', () => {\n"
            "    expect(add(2, 3)).toBe(5);\n"
            "});\n"
        ),
    },
    "java-maven-ci": {
        "pom.xml": (
            "<project xmlns=\"http://maven.apache.org/POM/4.0.0\" "
            "xmlns:xsi=\"http://www.w3.org/2001/XMLSchema-instance\" "
            "xsi:schemaLocation=\"http://maven.apache.org/POM/4.0.0 "
            "https://maven.apache.org/xsd/maven-4.0.0.xsd\">\n"
            "  <modelVersion>4.0.0</modelVersion>\n"
            "  <groupId>com.example</groupId>\n"
            "  <artifactId>my-app</artifactId>\n"
            "  <version>1.0-SNAPSHOT</version>\n"
            "  <properties>\n"
            "    <maven.compiler.source>17</maven.compiler.source>\n"
            "    <maven.compiler.target>17</maven.compiler.target>\n"
            "    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>\n"
            "  </properties>\n"
            "  <build>\n"
            "    <plugins>\n"
            "      <plugin>\n"
            "        <groupId>org.jacoco</groupId>\n"
            "        <artifactId>jacoco-maven-plugin</artifactId>\n"
            "        <version>0.8.12</version>\n"
            "        <executions>\n"
            "          <execution>\n"
            "            <goals><goal>prepare-agent</goal></goals>\n"
            "          </execution>\n"
            "          <execution>\n"
            "            <id>report</id>\n"
            "            <phase>test</phase>\n"
            "            <goals><goal>report</goal></goals>\n"
            "          </execution>\n"
            "        </executions>\n"
            "      </plugin>\n"
            "    </plugins>\n"
            "  </build>\n"
            "</project>\n"
        ),
    },
        "java-gradle-ci": {
        "settings.gradle": (
            "rootProject.name = 'my-gradle-app'\n"
        ),
        "build.gradle": (
            "plugins {\n"
            "    id 'java'\n"
            "}\n\n"
            "group = 'com.example'\n"
            "version = '1.0.0'\n\n"
            "java {\n"
            "    toolchain {\n"
            "        languageVersion = JavaLanguageVersion.of(17)\n"
            "    }\n"
            "}\n\n"
            "repositories {\n"
            "    mavenCentral()\n"
            "}\n\n"
            "dependencies {\n"
            "    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'\n"
            "}\n\n"
            "test {\n"
            "    useJUnitPlatform()\n"
            "}\n"
        ),
        "src/main/java/App.java": (
            "public class App {\n"
            "    public static int add(int a, int b) {\n"
            "        return a + b;\n"
            "    }\n\n"
            "    public static void main(String[] args) {\n"
            "        System.out.println(\"Result: \" + add(2, 3));\n"
            "    }\n"
            "}\n"
        ),
        "src/test/java/AppTest.java": (
            "import org.junit.jupiter.api.Test;\n"
            "import static org.junit.jupiter.api.Assertions.assertEquals;\n\n"
            "class AppTest {\n"
            "    @Test\n"
            "    void addsTwoNumbers() {\n"
            "        assertEquals(5, App.add(2, 3));\n"
            "    }\n"
            "}\n"
        ),
    },
    "docker-build-push": {
        "Dockerfile": (
            "FROM python:3.11-slim\nWORKDIR /app\n"
            "COPY requirements.txt .\nRUN pip install -r requirements.txt\n"
            "COPY . .\nCMD [\"python\", \"app.py\"]\n"
        ),
        ".dockerignore": "__pycache__\n*.pyc\nvenv\n.git\n",
    },
        "kubernetes-deploy": {
            "helm/Chart.yaml": (
                "apiVersion: v2\n"
                "name: my-app\n"
                "description: My App Helm Chart\n"
                "version: 0.1.0\n"
            ),
            "helm/values.yaml": (
                "replicaCount: 1\n"
                "image:\n"
                "  repository: my-app\n"
                "  tag: latest\n"
                "  pullPolicy: IfNotPresent\n"
                "service:\n"
                "  type: ClusterIP\n"
                "  port: 80\n"
                "containerPort: 8080\n"
            ),
            "helm/templates/deployment.yaml": (
                "apiVersion: apps/v1\n"
                "kind: Deployment\n"
                "metadata:\n"
                "  name: {{ .Release.Name }}\n"
                "  labels:\n"
                "    app: {{ .Release.Name }}\n"
                "spec:\n"
                "  replicas: {{ .Values.replicaCount }}\n"
                "  selector:\n"
                "    matchLabels:\n"
                "      app: {{ .Release.Name }}\n"
                "  template:\n"
                "    metadata:\n"
                "      labels:\n"
                "        app: {{ .Release.Name }}\n"
                "    spec:\n"
                "      containers:\n"
                "        - name: my-app\n"
                "          image: \"{{ .Values.image.repository }}:{{ .Values.image.tag }}\"\n"
                "          imagePullPolicy: {{ .Values.image.pullPolicy }}\n"
                "          ports:\n"
                "            - containerPort: {{ .Values.containerPort }}\n"
            ),
            "helm/templates/service.yaml": (
                "apiVersion: v1\n"
                "kind: Service\n"
                "metadata:\n"
                "  name: {{ .Release.Name }}\n"
                "spec:\n"
                "  type: {{ .Values.service.type }}\n"
                "  selector:\n"
                "    app: {{ .Release.Name }}\n"
                "  ports:\n"
                "    - port: {{ .Values.service.port }}\n"
                "      targetPort: {{ .Values.containerPort }}\n"
                "      protocol: TCP\n"
            ),
        },
    "terraform-iac": {
        "main.tf": "# Define your Terraform resources here\n\nprovider \"aws\" {\n  region = var.region\n}\n",
        "variables.tf": "variable \"region\" {\n  default = \"us-east-1\"\n}\n",
        "terraform.tfvars": "region = \"us-east-1\"\n",
        ".terraform-version": "1.6.0\n",
    },
    "security-scan": {
        ".trivyignore": "# Add CVE IDs to ignore\n# CVE-2021-XXXXX\n",
    },
    "static-site-deploy": {
        "package.json": (
            '{\n'
            '  "name": "my-static-site",\n'
            '  "version": "1.0.0",\n'
            '  "scripts": {\n'
            '    "build": "node build.js"\n'
            '  }\n'
            '}\n'
        ),
        "build.js": (
            'const fs = require("fs");\n'
            'const path = require("path");\n'
            'const outputDir = path.join(__dirname, "dist");\n'
            'fs.mkdirSync(outputDir, { recursive: true });\n'
            'fs.copyFileSync(\n'
            '    path.join(__dirname, "index.html"),\n'
            '    path.join(outputDir, "index.html")\n'
            ');\n'
            'console.log("Static site built successfully.");\n'
        ),
        "index.html": (
            '<!DOCTYPE html>\n'
            '<html lang="en">\n'
            '<head><meta charset="UTF-8"><title>My Static Site</title></head>\n'
            '<body><h1>Hello from my static site!</h1></body>\n'
            '</html>\n'
        ),
    },
}


def generate_files(template_id: str, output_dir: str, params: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    """
    Generate Jenkinsfile + supporting files for a template.
    Returns a dict of {relative_path: content}.
    """
    meta = get_template_by_id(template_id)
    if not meta:
        raise ValueError(f"Template '{template_id}' not found.")

    merged_params = dict(meta.parameters)
    if params:
        merged_params.update(params)

    # Render Jenkinsfile
    raw = JENKINSFILES.get(template_id, "// Jenkinsfile for " + meta.name + "\npipeline { agent any stages {} }")
    jenkinsfile_content = raw.format(**{k: v for k, v in merged_params.items()})

    files: Dict[str, str] = {"Jenkinsfile": jenkinsfile_content}

    # Add extra supporting files
    if template_id in EXTRA_FILES:
        files.update(EXTRA_FILES[template_id])

    # Write files
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    written = {}
    for rel_path, content in files.items():
        full_path = out / rel_path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        if not full_path.exists():
            full_path.write_text(content)
            written[rel_path] = str(full_path)

    return written
