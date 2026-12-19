pipeline {
    agent { label 'docker-build-agent' }

    options {
        skipDefaultCheckout()
        disableConcurrentBuilds()
    }
    triggers { pollSCM('H/5 * * * *') }
    parameters {
        booleanParam(name: 'FAILURE_PROBE', defaultValue: false, description: 'Invalidate one disposable foundation fixture to verify the quality gate')
    }
    stages {
        stage('Checkout Source Code') {
            steps {
                deleteDir()
                checkout scm
                script {
                    env.CI_IMAGE_TAG = "p1-${env.BUILD_NUMBER}-" + sh(script: 'git rev-parse --short=12 HEAD', returnStdout: true).trim()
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
                    docker image inspect rag-test-backend:phase3 >/dev/null
                '''
            }
        }
        stage('Build Docker Images') {
            steps { sh 'python3 tests/docker/mandatory.py build' }
        }
        stage('Automated Regression Testing') {
            steps {
                script {
                    env.TEST_STATUS = sh(script: 'python3 tests/docker/mandatory.py test' +
                        (params.FAILURE_PROBE ? ' --failure-probe' : ''), returnStatus: true).toString()
                }
            }
        }
        stage('Quality Gate') {
            steps {
                catchError(buildResult: 'FAILURE', stageResult: 'FAILURE') {
                    sh 'python3 tests/docker/mandatory.py gate'
                    script {
                        if (env.TEST_STATUS != '0') { error('Mandatory test runner failed') }
                    }
                }
            }
        }
        stage('Report Publishing') {
            steps {
                archiveArtifacts artifacts: 'tests/reports/**', allowEmptyArchive: false
                junit testResults: 'tests/reports/*.xml', allowEmptyResults: false
            }
        }
    }
}