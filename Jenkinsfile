
pipeline {
    agent { label 'docker-build-agent' }

    environment {
        TRIVY_CACHE_DIR = '/home/jenkins/agent/.trivy-cache'
    }

    options {
        skipDefaultCheckout()
        disableConcurrentBuilds()
    }

    triggers {
        pollSCM('H/5 * * * *')
    }

    parameters {
        booleanParam(
            name: 'FAILURE_PROBE',
            defaultValue: false,
            description: 'Verify the quality gate'
        )
    }

    stages {

        stage('Checkout Source Code') {
            steps {
                deleteDir()
                checkout scm

                script {
                    env.CI_IMAGE_TAG = "p1-${env.BUILD_NUMBER}-" +
                        sh(
                            script: 'git rev-parse --short=12 HEAD',
                            returnStdout: true
                        ).trim()
                }
            }
        }

        stage('Environment Validation') {
            steps {
                sh '''
                    set -eu
                    python3 --version
                    java -version
                    git --version
                    docker version --format '{{.Server.Version}}'
                    docker compose version
                    docker buildx version
                    trivy --version
                    docker image inspect rag-test-backend:phase3 >/dev/null
                '''
            }
        }

        stage('Build Docker Images') {
            steps {
                sh 'python3 tests/docker/mandatory.py build --tag "$CI_IMAGE_TAG"'
            }
        }

        stage('Automated Regression Testing') {
            steps {
                script {
                    env.TEST_STATUS = sh(
                        script: 'python3 tests/docker/mandatory.py test --tag "$CI_IMAGE_TAG"' +
                        (params.FAILURE_PROBE ? ' --failure-probe' : ''),
                        returnStatus: true
                    ).toString()
                }
            }
        }

        stage('Quality Gate') {
            steps {
                sh 'python3 tests/docker/mandatory.py gate'

                script {
                    if (env.TEST_STATUS != '0') {
                        error('Mandatory regression tests failed')
                    }

                    if (params.FAILURE_PROBE) {
                        error('Failure probe builds cannot be released')
                    }
                }
            }
        }

        stage('Trivy Database Update') {
            steps {
                sh 'trivy image --download-db-only'
            }
        }

        stage('Security Scanning') {
            steps {
                script {
                    env.SECURITY_STATUS = sh(
                        script: '''
                            python3 tests/docker/audit_layers.py \
                                "rag-ci-backend:$CI_IMAGE_TAG" \
                                "rag-ci-frontend:$CI_IMAGE_TAG"
                        ''',
                        returnStatus: true
                    ).toString()
                }
            }
        }

        stage('Security Gate') {
            steps {
                script {
                    if (env.SECURITY_STATUS != '0') {
                        error('Security checks failed. Release blocked.')
                    }

                    echo 'Security checks passed.'
                }
            }
        }
    }

    post {
        always {
            archiveArtifacts(
                artifacts: 'tests/reports/**',
                allowEmptyArchive: true
            )

            script {
                if (env.TEST_STATUS != null) {
                    junit(
                        testResults: 'tests/reports/*.xml',
                        allowEmptyResults: false
                    )
                }
            }
        }

        success {
            echo 'Pipeline completed successfully.'
        }

        failure {
            echo 'Pipeline failed. Check archived reports.'
        }
    }
}
