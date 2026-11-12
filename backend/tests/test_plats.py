from backend.tests.test_stockwise import client


def test_plats_list():
    response = client.get('/api/plats')
    assert response.status_code == 200
