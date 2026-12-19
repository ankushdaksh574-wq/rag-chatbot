ARG APP_IMAGE
FROM rag-test-backend:phase3 AS models
FROM ${APP_IMAGE}
COPY --from=models /opt/test-models/ /opt/test-models/
COPY pytest.ini .
COPY tests/ tests/
COPY tests/docker/bootstrap.py test_bootstrap.py
RUN mkdir -p /reports
CMD ["python", "-m", "uvicorn", "test_bootstrap:app", "--host", "0.0.0.0", "--port", "8000"]