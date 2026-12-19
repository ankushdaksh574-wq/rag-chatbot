import pytest
from tests.utils.api import HEALTH, validate


@pytest.mark.api
def test_backend_health(api_client):
    response = api_client.get()
    data = validate(response, 200, HEALTH)

    assert data["status"] == "Server is running successfully." 