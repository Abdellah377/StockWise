from backend.tests.test_stockwise import client


def test_recettes_list():
    response = client.get('/api/recettes')
    assert response.status_code == 200
