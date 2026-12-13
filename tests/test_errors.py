import unittest
from unittest.mock import patch

from app import create_app, db


class ErrorHandlerTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app('default', {
            'TESTING': True,
            'SQLALCHEMY_DATABASE_URI': 'sqlite:///:memory:',
        })
        self.client = self.app.test_client()
        self.context = self.app.app_context()
        self.context.push()
        self.addCleanup(self.context.pop)
        self.addCleanup(db.session.remove)

    def test_unknown_api_route_returns_json_404(self):
        response = self.client.get('/api/does-not-exist')

        self.assertEqual(response.status_code, 404)
        self.assertTrue(response.is_json)
        self.assertEqual(
            response.json,
            {'success': False, 'message': 'Not found'},
        )

    def test_wrong_method_on_api_route_returns_json_405(self):
        response = self.client.delete('/api/ml_model')

        self.assertEqual(response.status_code, 405)
        self.assertTrue(response.is_json)
        self.assertFalse(response.json['success'])

    def test_unhandled_error_on_api_route_returns_json_500(self):
        self.app.config['PROPAGATE_EXCEPTIONS'] = False

        with patch(
            'app.services.ml_model_service.MlModelService.get_all',
            side_effect=RuntimeError('boom'),
        ):
            response = self.client.get('/api/ml_model')

        self.assertEqual(response.status_code, 500)
        self.assertTrue(response.is_json)
        self.assertEqual(
            response.json,
            {'success': False, 'message': 'Internal server error'},
        )

    def test_non_api_route_keeps_html_404(self):
        response = self.client.get('/does-not-exist')

        self.assertEqual(response.status_code, 404)
        self.assertFalse(response.is_json)


if __name__ == '__main__':
    unittest.main()
