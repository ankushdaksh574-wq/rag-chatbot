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

        stage('Validate Configuration') {
            steps {
                sh 'docker compose config --quiet'
            }
        }

        stage('Build Docker Images') {
            steps {
                sh 'docker compose -p rag-ci build'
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