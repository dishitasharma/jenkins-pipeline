pipeline {
    agent any

    environment {
        PYTHON_VERSION = '3.12'
        TEST_DIR       = 'tests/'
        COVERAGE_THRESHOLD = '90'
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Setup Python') {
            steps {
                sh """
                    python${PYTHON_VERSION} -m venv venv
                    . venv/bin/activate
                    pip install --upgrade pip
                    pip install -r requirements.txt
                    pip install flake8 pytest pytest-cov
                """
            }
        }

        stage('Lint') {
            steps {
                sh '. venv/bin/activate && flake8 . --max-line-length=120 --exclude=venv'
            }
        }

        stage('Test') {
            steps {
                sh ". venv/bin/activate && pytest ${TEST_DIR} --cov=. --cov-report=xml --cov-fail-under=${COVERAGE_THRESHOLD} -v"
            }
            post {
                always {
                    junit 'test-results/*.xml'
                    publishCoverage adapters: [coberturaAdapter('coverage.xml')]
                }
            }
        }

        stage('Package') {
            when { branch 'main' }
            steps {
                sh '. venv/bin/activate && python setup.py sdist bdist_wheel'
            }
        }
    }

    post {
        always {
            cleanWs()
        }
        failure {
            mail to: '${NOTIFY_EMAIL}',
                 subject: "FAILED: ${env.JOB_NAME} [${env.BUILD_NUMBER}]",
                 body: "Check console: ${env.BUILD_URL}"
        }
    }
}
