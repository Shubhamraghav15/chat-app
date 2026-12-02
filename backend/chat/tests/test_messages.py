from django.contrib.auth.models import User
from rest_framework import status
from rest_framework.test import APITestCase

from chat.models import Message


class MessageHistoryTests(APITestCase):
    def setUp(self):
        self.alice = User.objects.create_user(username="alice", password="pass-12345")
        self.bob = User.objects.create_user(username="bob", password="pass-12345")
        self.carol = User.objects.create_user(username="carol", password="pass-12345")
        Message.objects.create(sender=self.alice, receiver=self.bob, text="hi bob")
        Message.objects.create(sender=self.bob, receiver=self.alice, text="hi alice")
        Message.objects.create(sender=self.carol, receiver=self.bob, text="carol to bob")

    def test_history_requires_authentication(self):
        response = self.client.get(f"/api/chat/messages/{self.bob.id}/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_history_contains_only_the_two_users_conversation(self):
        self.client.force_authenticate(user=self.alice)
        response = self.client.get(f"/api/chat/messages/{self.bob.id}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(sorted(m["text"] for m in response.data), ["hi alice", "hi bob"])

    def test_history_is_capped_at_50_messages(self):
        Message.objects.bulk_create(
            Message(sender=self.alice, receiver=self.bob, text=f"msg {i}") for i in range(60)
        )
        self.client.force_authenticate(user=self.alice)
        response = self.client.get(f"/api/chat/messages/{self.bob.id}/")
        self.assertEqual(len(response.data), 50)
