import json

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from django.contrib.auth import get_user_model

MAX_MESSAGE_LENGTH = 2000


def notification_group(user_id):
    return f"user_{user_id}_notifications"


class ChatConsumer(AsyncWebsocketConsumer):
    """One-to-one chat between the signed-in user and the user id in the URL."""

    async def connect(self):
        user = self.scope["user"]
        if user.is_anonymous:
            await self.close()
            return

        self.other_user_id = int(self.scope["url_route"]["kwargs"]["other_user_id"])
        if self.other_user_id == user.id or not await self._user_exists(self.other_user_id):
            await self.close()
            return

        low, high = sorted((user.id, self.other_user_id))
        self.room_name = f"chat_{low}_{high}"
        await self.channel_layer.group_add(self.room_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, "room_name"):
            await self.channel_layer.group_discard(self.room_name, self.channel_name)

    async def receive(self, text_data=None, bytes_data=None):
        try:
            text = str(json.loads(text_data).get("text", "")).strip()
        except (TypeError, ValueError, AttributeError):
            return
        if not text or len(text) > MAX_MESSAGE_LENGTH:
            return

        # The receiver always comes from the URL, never from the client payload,
        # so a user can only write into the conversation they are connected to.
        message = await self._save_message(text)
        payload = {
            "id": message.id,
            "text": message.text,
            "sender_id": self.scope["user"].id,
            "timestamp": message.timestamp.isoformat(),
        }
        await self.channel_layer.group_send(
            self.room_name,
            {"type": "chat.message", "message": payload, "sender_channel_name": self.channel_name},
        )
        await self.channel_layer.group_send(
            notification_group(self.other_user_id),
            {
                "type": "notify",
                "message": {
                    "from_user_id": payload["sender_id"],
                    "text": payload["text"],
                    "timestamp": payload["timestamp"],
                },
            },
        )

    async def chat_message(self, event):
        if event.get("sender_channel_name") == self.channel_name:
            return
        await self.send(text_data=json.dumps(event["message"]))

    @database_sync_to_async
    def _user_exists(self, user_id):
        return get_user_model().objects.filter(id=user_id).exists()

    @database_sync_to_async
    def _save_message(self, text):
        from .models import Message

        return Message.objects.create(
            sender=self.scope["user"], receiver_id=self.other_user_id, text=text
        )


class NotificationConsumer(AsyncWebsocketConsumer):
    """Pushes a small event to a user whenever someone sends them a message."""

    async def connect(self):
        user = self.scope["user"]
        if user.is_anonymous:
            await self.close()
            return
        self.group_name = notification_group(user.id)
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def notify(self, event):
        await self.send(text_data=json.dumps(event["message"]))
