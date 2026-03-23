from django.db.models.signals import m2m_changed
from django.dispatch import receiver
from django.core.mail import send_mail
from django.contrib.auth.models import User
from django.contrib.auth.signals import user_logged_out
from django.utils import timezone
from datetime import timedelta
from .models import ChatGroup, UserProfile

# Diagnostic print
print("Loading chatbot_app signals...")

@receiver(m2m_changed, sender=ChatGroup.members.through)
def group_members_changed(sender, instance, action, pk_set, **kwargs):
    if action == "post_add":
        for user_id in pk_set:
            try:
                user = User.objects.get(id=user_id)
                user_email = user.email if user.email else f"{user.username}@example.com"
                
                print(f"Sending email to {user_email} about group {instance.name}")
                
                send_mail(
                    subject=f"Added to group: {instance.name}",
                    message=f"Hello {user.username},\n\nYou have been added to the group '{instance.name}' by admin.",
                    from_email="admin@slackchatbot.com",
                    recipient_list=[user_email],
                    fail_silently=False,
                )
            except User.DoesNotExist:
                pass

@receiver(user_logged_out)
def on_user_logout(sender, request, user, **kwargs):
    if user:
        print(f"User logged out: {user.username}, marking as offline.")
        profile, _ = UserProfile.objects.get_or_create(user=user)
        profile.is_online = False
        profile.last_seen = timezone.now() - timedelta(minutes=10)
        profile.save()
