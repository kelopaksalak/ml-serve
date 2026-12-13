import unittest

from app import create_app


def make_client(**overrides):
    config = {
        'TESTING': True,
        'SQLALCHEMY_DATABASE_URI': 'sqlite:///:memory:',
    }
    config.update(overrides)
    return create_app('default', config).test_client()


class CorsTests(unittest.TestCase):
    def test_cors_is_disabled_by_default(self):
        client = make_client()

        response = client.get(
            '/api/ml_model',
            headers={'Origin': 'https://example.com'},
        )

        self.assertNotIn('Access-Control-Allow-Origin', response.headers)

    def test_cors_allows_a_configured_origin(self):
        client = make_client(CORS_ORIGINS='https://example.com')

        response = client.get(
            '/api/ml_model',
            headers={'Origin': 'https://example.com'},
        )

        self.assertEqual(
            response.headers.get('Access-Control-Allow-Origin'),
            'https://example.com',
        )

    def test_cors_answers_a_preflight_request(self):
        client = make_client(CORS_ORIGINS='*')

        response = client.options('/api/ml_model', headers={
            'Origin': 'https://example.com',
            'Access-Control-Request-Method': 'POST',
            'Access-Control-Request-Headers': 'Content-Type',
        })

        self.assertIn(response.status_code, (200, 204))
        self.assertIn(
            response.headers.get('Access-Control-Allow-Origin'),
            {'*', 'https://example.com'},
        )
        self.assertIn(
            'POST',
            response.headers.get('Access-Control-Allow-Methods', ''),
        )


if __name__ == '__main__':
    unittest.main()
