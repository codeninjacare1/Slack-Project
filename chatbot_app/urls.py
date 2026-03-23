from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

# Main URL patterns
urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('login/', auth_views.LoginView.as_view(template_name='chatbot_app/login.html'), name='login'),
    path('signup/', views.signup_view, name='signup'),
    path('logout/', auth_views.LogoutView.as_view(next_page='login'), name='logout'),
    path('chat/user/<int:user_id>/', views.chat_view, name='chat_user'),
    path('chat/group/<int:group_id>/', views.chat_view, name='chat_group'),
    path('chat/user/<int:user_id>/poll/', views.get_messages, name='poll_user'),
    path('chat/group/<int:group_id>/poll/', views.get_messages, name='poll_group'),
    path('group/create/', views.create_group, name='create_group'),
    path('message/delete/<int:msg_id>/', views.delete_message, name='delete_message'),
    path('message/edit/<int:msg_id>/', views.edit_message, name='edit_message'),
    path('message/get/<int:msg_id>/', views.get_message_partial, name='get_message_partial'),
    path('profile/edit/', views.edit_profile, name='edit_profile'),
    path('group/invitation/<uuid:token>/confirm/', views.confirm_group_invitation, name='confirm_group_invitation'),
    path('group/invitation/<uuid:token>/decline/', views.decline_group_invitation, name='decline_group_invitation'),
    path('group/<int:group_id>/add/', views.add_group_member, name='add_group_member'),
    path('group/<int:group_id>/manage/', views.manage_group, name='manage_group'),
    path('group/<int:group_id>/remove/<int:user_id>/', views.remove_group_member, name='remove_group_member'),
    path('group/<int:group_id>/leave/', views.leave_group, name='leave_group'),
    path('unread-counts/', views.get_unread_counts, name='get_unread_counts'),
    path('group/<int:group_id>/details/', views.group_details, name='group_info'),
]
