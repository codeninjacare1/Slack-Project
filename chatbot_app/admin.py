from django.contrib import admin
from .models import ChatGroup, Message, UserProfile

class MessageAdmin(admin.ModelAdmin):
    list_display = ('sender', 'content', 'group', 'timestamp')
    list_filter = ('sender', 'group', 'timestamp')
    search_fields = ('content', 'sender__username')

admin.site.register(ChatGroup)
admin.site.register(Message, MessageAdmin)
admin.site.register(UserProfile)
