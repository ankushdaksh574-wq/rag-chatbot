pipeline {
    agent { label 'docker-agent' }

    options {
        skipDefaultCheckout()
        disableConcurrentBuilds()
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Verify Docker') {
            steps {
                sh 'docker version'
                sh 'docker compose version'
            }
        }

        stage('Validate and Build') {
            steps {
                withCredentials([
                    file(
                        credentialsId: 'rag-env-file',
                        variable: 'ENV_FILE'
                    )
                ]) {
                    sh '''
                        set +x
                        umask 077
                        trap 'rm -f .env' EXIT

                        cp "$ENV_FILE" .env

                        docker compose -p rag-ci config --quiet
                        docker compose -p rag-ci build
                    '''
                }
            }
        }
    }

    post {
        success {
            echo 'Docker images built successfully'
        }

        failure {
            echo 'CI pipeline failed'
        }
    }
} 