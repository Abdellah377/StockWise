from backend.tests.test_stockwise import client


def test_consommations_list():
    response = client.get('/api/consommations/reelles')
    assert response.status_code == 200
