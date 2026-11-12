from backend.tests.test_stockwise import client


def test_analytics_dashboard():
    response = client.get('/api/analytics/dashboard')
    assert response.status_code == 200
