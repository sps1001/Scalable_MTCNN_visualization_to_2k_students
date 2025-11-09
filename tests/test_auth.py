"""
Tests for authentication
"""
import unittest
from app import create_app, db
from app.models import User
from werkzeug.security import generate_password_hash

class AuthTestCase(unittest.TestCase):
    """Test authentication functionality"""
    
    def setUp(self):
        self.app = create_app('development')
        self.app.config['TESTING'] = True
        self.app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        self.client = self.app.test_client()
        
        with self.app.app_context():
            db.create_all()
            # Create test user
            user = User(
                username='testuser',
                password_hash=generate_password_hash('testpass'),
                role='teacher'
            )
            db.session.add(user)
            db.session.commit()
    
    def tearDown(self):
        with self.app.app_context():
            db.drop_all()
    
    def test_login_page_loads(self):
        """Test login page loads"""
        response = self.client.get('/auth/login')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Login', response.data)
    
    def test_login_success(self):
        """Test successful login"""
        response = self.client.post('/auth/login', data={
            'username': 'testuser',
            'password': 'testpass'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
    
    def test_login_failure(self):
        """Test failed login"""
        response = self.client.post('/auth/login', data={
            'username': 'testuser',
            'password': 'wrongpass'
        })
        self.assertIn(b'Invalid', response.data)

if __name__ == '__main__':
    unittest.main()

