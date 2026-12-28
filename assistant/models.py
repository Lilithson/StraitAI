from django.conf import settings
from django.db import models


class Conversation(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    role = models.CharField(max_length=10)
    offering = models.ForeignKey("academics.CourseOffering", null=True, on_delete=models.CASCADE)
    # Invalidate history if the set of authorized courses changes.
    scope = models.CharField(max_length=64)
    title = models.CharField(max_length=80)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["owner", "role", "-updated_at", "-id"])]


class Message(models.Model):
    conversation = models.ForeignKey(Conversation, related_name="messages", on_delete=models.CASCADE)
    author = models.CharField(max_length=9, choices=[("user", "You"), ("assistant", "AI")])
    body = models.TextField()
    # Keep only cited display values. Follow-ups send the template without local labels.
    references = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        indexes = [models.Index(fields=["conversation", "id"])]


class Attempt(models.Model):
    """Independent of chat deletion, including failures and abandoned requests."""

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    request_id = models.UUIDField()
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    pending = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["owner", "request_id"], name="assistant_once"),
        ]
        indexes = [models.Index(fields=["owner", "created_at"])]
