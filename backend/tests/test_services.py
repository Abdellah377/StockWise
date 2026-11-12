from backend.tests.test_stockwise import client


def test_services_list():
    response = client.get('/api/services')
    assert response.status_code == 200
