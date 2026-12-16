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

        stage('Automated Smoke Testing') {
            parallel {
                stage('Backend Test') {
                    steps {
                        sh '''
                            docker run --rm --entrypoint python \
                            rag-ci-backend:latest \
                            -c "import fastapi, langchain, chromadb, sentence_transformers; print('Backend test passed')"
                        '''
                    }
                }

                stage('Frontend Test') {
                    steps {
                        sh '''
                            docker run --rm --entrypoint nginx \
                            rag-ci-frontend:latest -t
                        '''
                    }
                }
            }
        }
    }

    post {
        success {
            echo 'Docker build and smoke tests passed'
        }

        failure {
            echo 'CI pipeline failed'
        }
    }
} 