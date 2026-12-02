from channels.testing import WebsocketCommunicator
from django.contrib.auth.models import User
from django.test import TransactionTestCase
from rest_framework_simplejwt.tokens import AccessToken

from chat.models import Message
from config.asgi import application


def ws_url(path, user):
    return f"{path}?token={AccessToken.for_user(user)}"


class ChatWebSocketTests(TransactionTestCase):
    def setUp(self):
        self.alice = User.objects.create_user(username="alice", password="pass-12345")
        self.bob = User.objects.create_user(username="bob", password="pass-12345")
        self.carol = User.objects.create_user(username="carol", password="pass-12345")

    async def test_rejects_connection_without_token(self):
        communicator = WebsocketCommunicator(application, f"/ws/chat/{self.bob.id}/")
        connected, _ = await communicator.connect()
        self.assertFalse(connected)

    async def test_rejects_connection_with_invalid_token(self):
        communicator = WebsocketCommunicator(application, f"/ws/chat/{self.bob.id}/?token=not-a-jwt")
        connected, _ = await communicator.connect()
        self.assertFalse(connected)

    async def test_rejects_chat_with_unknown_user(self):
        communicator = WebsocketCommunicator(application, ws_url("/ws/chat/999999/", self.alice))
        connected, _ = await communicator.connect()
        self.assertFalse(connected)

    async def test_message_is_saved_and_delivered_to_the_other_user(self):
        alice_ws = WebsocketCommunicator(application, ws_url(f"/ws/chat/{self.bob.id}/", self.alice))
        bob_ws = WebsocketCommunicator(application, ws_url(f"/ws/chat/{self.alice.id}/", self.bob))
        self.assertTrue((await alice_ws.connect())[0])
        self.assertTrue((await bob_ws.connect())[0])

        await alice_ws.send_json_to({"text": "hello bob"})
        received = await bob_ws.receive_json_from(timeout=2)

        self.assertEqual(received["text"], "hello bob")
        self.assertEqual(received["sender_id"], self.alice.id)
        self.assertTrue(await alice_ws.receive_nothing())  # sender is not echoed
        await alice_ws.disconnect()
        await bob_ws.disconnect()

    async def test_client_cannot_redirect_message_to_another_user(self):
        alice_ws = WebsocketCommunicator(application, ws_url(f"/ws/chat/{self.bob.id}/", self.alice))
        await alice_ws.connect()
        # A tampered payload naming carol must still land in the alice-bob conversation.
        await alice_ws.send_json_to({"text": "sneaky", "to": self.carol.id})
        await alice_ws.receive_nothing()
        await alice_ws.disconnect()

        message = await Message.objects.aget(text="sneaky")
        self.assertEqual(message.receiver_id, self.bob.id)

    async def test_empty_message_is_ignored(self):
        alice_ws = WebsocketCommunicator(application, ws_url(f"/ws/chat/{self.bob.id}/", self.alice))
        await alice_ws.connect()
        await alice_ws.send_json_to({"text": "   "})
        await alice_ws.receive_nothing()
        await alice_ws.disconnect()
        self.assertEqual(await Message.objects.acount(), 0)

    async def test_receiver_gets_a_notification(self):
        bob_notifications = WebsocketCommunicator(application, ws_url("/ws/notifications/", self.bob))
        alice_ws = WebsocketCommunicator(application, ws_url(f"/ws/chat/{self.bob.id}/", self.alice))
        self.assertTrue((await bob_notifications.connect())[0])
        await alice_ws.connect()

        await alice_ws.send_json_to({"text": "ping"})
        notification = await bob_notifications.receive_json_from(timeout=2)

        self.assertEqual(notification["from_user_id"], self.alice.id)
        self.assertEqual(notification["text"], "ping")
        await alice_ws.disconnect()
        await bob_notifications.disconnect()
