from backend.tests.test_stockwise import client


def test_lots_list():
    response = client.get('/api/lots')
    assert response.status_code == 200
