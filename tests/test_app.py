import unittest
import unittest.mock

from app import app, API_REQUESTS


class MedStatTestCase(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True)
        self.client = app.test_client()

    def test_home_and_chapter_routes(self):
        self.assertEqual(self.client.get('/').status_code, 200)
        self.assertEqual(self.client.get('/chapter/1').status_code, 200)
        self.assertEqual(self.client.get('/chapter/10_11').status_code, 200)

    def test_navigation_routes(self):
        for route in ('/proposal-builder', '/ai-tools', '/ai-assistant', '/ethics'):
            with self.subTest(route=route):
                self.assertEqual(self.client.get(route).status_code, 200)

    def test_missing_chapter_returns_404(self):
        self.assertEqual(self.client.get('/chapter/not-found').status_code, 404)

    def test_home_displays_chapter_summary(self):
        response = self.client.get('/')
        self.assertIn('Khái niệm, vai trò', response.get_data(as_text=True))

    def test_quiz_works_with_offline_fallback(self):
        response = self.client.post('/api/quiz', json={'chapterId': '1'})
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload['source'], 'offline')
        self.assertEqual(len(payload['data']), 20)

    def test_status_reports_missing_api_key(self):
        response = self.client.get('/api/status')
        self.assertEqual(response.status_code, 200)
        self.assertIn(response.get_json()['gemini'], ('configured', 'missing_api_key'))
        if response.get_json()['gemini'] == 'configured':
            self.assertEqual(response.get_json()['available_models'], ['gemini-2.5-flash-lite'])

    def test_assistant_rejects_malformed_json(self):
        response = self.client.post('/api/assistant', data='not-json', content_type='text/plain')
        self.assertEqual(response.status_code, 400)

    def test_assistant_rejects_empty_query(self):
        response = self.client.post('/api/assistant', json={'query': '   '})
        self.assertEqual(response.status_code, 400)

    def test_assistant_rejects_overlong_query(self):
        response = self.client.post('/api/assistant', json={'query': 'x' * 4001})
        self.assertEqual(response.status_code, 400)

    def test_api_rate_limit(self):
        API_REQUESTS.clear()
        with unittest.mock.patch('app.MAX_API_REQUESTS', 2):
            self.client.post('/api/scenario', json={})
            self.client.post('/api/scenario', json={})
            response = self.client.post('/api/scenario', json={})
            self.assertEqual(response.status_code, 429)


if __name__ == '__main__':
    unittest.main()
