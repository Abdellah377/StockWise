from backend.tests.test_stockwise import client


def test_ventes_list():
    response = client.get('/api/ventes')
    assert response.status_code == 200
