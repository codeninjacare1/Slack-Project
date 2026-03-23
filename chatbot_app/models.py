from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone

class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    avatar = models.ImageField(upload_to='avatars/', default='avatars/default.png', blank=True)
    is_online = models.BooleanField(default=False)
    last_seen = models.DateTimeField(default=timezone.now)

    @property
    def is_currently_online(self):
        if self.last_seen:
            return (timezone.now() - self.last_seen).total_seconds() < 60  # 1 minute threshold
        return False

    def __str__(self):
        return self.user.username

class ChatGroup(models.Model):
    name = models.CharField(max_length=100)
    admin = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_groups')
    members = models.ManyToManyField(User, related_name='chat_groups')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

class Message(models.Model):
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_messages')
    group = models.ForeignKey(ChatGroup, on_delete=models.CASCADE, null=True, blank=True, related_name='messages')
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True, related_name='received_messages')
    
    content = models.TextField(blank=True)
    file = models.FileField(upload_to='uploads/', null=True, blank=True) # Keeping for backward compatibility
    is_read = models.BooleanField(default=False)
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Message from {self.sender} at {self.timestamp}"
    
    class Meta:
        ordering = ['timestamp']

    @property
    def is_image(self):
        if self.file:
            name = self.file.name.lower()
            return name.endswith(('.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp'))
        return False

class MessageAttachment(models.Model):
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name='attachments')
    file = models.FileField(upload_to='uploads/')
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Attachment for message {self.message.id}"

    @property
    def is_image(self):
        if self.file:
            name = self.file.name.lower()
            return name.endswith(('.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp'))
        return False

import uuid

class GroupInvitation(models.Model):
    group = models.ForeignKey(ChatGroup, on_delete=models.CASCADE, related_name='invitations')
    invited_user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='group_invitations')
    invited_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_invitations')
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    is_accepted = models.BooleanField(default=False)

    def __str__(self):
        return f"Invitation for {self.invited_user} to {self.group}"

class GroupReadStatus(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='group_read_statuses')
    group = models.ForeignKey(ChatGroup, on_delete=models.CASCADE, related_name='read_statuses')
    last_read_timestamp = models.DateTimeField(default=timezone.now)

    class Meta:
        unique_together = ('user', 'group')

    def __str__(self):
        return f"{self.user.username} read {self.group.name} at {self.last_read_timestamp}"
