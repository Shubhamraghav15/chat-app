from django.contrib.auth.models import User
from rest_framework import status
from rest_framework.test import APITestCase

PASSWORD = "S3cure-pass-123"


class AuthTests(APITestCase):
    def test_register_creates_user_with_hashed_password(self):
        response = self.client.post(
            "/api/auth/register/", {"username": "alice", "password": PASSWORD}
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(username="alice")
        self.assertNotEqual(user.password, PASSWORD)
        self.assertTrue(user.check_password(PASSWORD))

    def test_register_rejects_short_password(self):
        response = self.client.post("/api/auth/register/", {"username": "alice", "password": "short"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_login_returns_access_and_refresh_tokens(self):
        User.objects.create_user(username="bob", password=PASSWORD)
        response = self.client.post("/api/auth/login/", {"username": "bob", "password": PASSWORD})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)

    def test_login_rejects_wrong_password(self):
        User.objects.create_user(username="bob", password=PASSWORD)
        response = self.client.post("/api/auth/login/", {"username": "bob", "password": "wrong-pass"})
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_refresh_returns_new_access_token(self):
        User.objects.create_user(username="bob", password=PASSWORD)
        tokens = self.client.post("/api/auth/login/", {"username": "bob", "password": PASSWORD}).data
        response = self.client.post("/api/auth/token/refresh/", {"refresh": tokens["refresh"]})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
