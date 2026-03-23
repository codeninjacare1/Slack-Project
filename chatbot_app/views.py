from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import HttpResponse, HttpResponseForbidden, JsonResponse
from django.contrib.auth import login
from .models import ChatGroup, Message, UserProfile, GroupInvitation, MessageAttachment, GroupReadStatus
from django.core.mail import send_mail
from django.utils import timezone

def get_sidebar_context(request):
    users = User.objects.all()
    groups = request.user.chat_groups.all()
    unread_counts = {}
    for u in users:
        count = Message.objects.filter(sender=u, recipient=request.user, is_read=False).count()
        if count > 0:
            unread_counts[f"user_{u.id}"] = count
            
    for g in groups:
        read_status, _ = GroupReadStatus.objects.get_or_create(user=request.user, group=g)
        count = Message.objects.filter(group=g, timestamp__gt=read_status.last_read_timestamp).count()
        if count > 0:
            unread_counts[f"group_{g.id}"] = count
    
    pending_invitations = GroupInvitation.objects.filter(invited_user=request.user, is_accepted=False)
    
    return {
        'users': users,
        'groups': groups,
        'unread_counts': unread_counts,
        'pending_invitations': pending_invitations
    }

def signup_view(request):
    if request.method == 'POST':
        username = request.POST['username']
        email = request.POST['email']
        password = request.POST['password']
        confirm_password = request.POST['confirm_password']

        if password != confirm_password:
            return render(request, 'chatbot_app/signup.html', {'error': 'Passwords do not match'})
        
        if User.objects.filter(username=username).exists():
            return render(request, 'chatbot_app/signup.html', {'error': 'Username already taken'})

        try:
            user = User.objects.create_user(username=username, email=email, password=password)
            UserProfile.objects.create(user=user)
            login(request, user)
            return redirect('dashboard')
        except Exception as e:
            return render(request, 'chatbot_app/signup.html', {'error': str(e)})

    return render(request, 'chatbot_app/signup.html')

@login_required
def dashboard(request):
    # Update online status
    profile, created = UserProfile.objects.get_or_create(user=request.user)
    profile.last_seen = timezone.now()
    profile.is_online = True
    profile.save()

    context = get_sidebar_context(request)
    return render(request, 'chatbot_app/dashboard.html', context)

@login_required
def chat_view(request, user_id=None, group_id=None):
    profile, created = UserProfile.objects.get_or_create(user=request.user)
    profile.last_seen = timezone.now()
    profile.is_online = True
    profile.save()

    if group_id:
        group = get_object_or_404(ChatGroup, id=group_id)
        if request.user not in group.members.all():
            return HttpResponseForbidden("Not a member of this group")
        
        # Find first unread message
        read_status, _ = GroupReadStatus.objects.get_or_create(user=request.user, group=group)
        first_unread = Message.objects.filter(group=group, timestamp__gt=read_status.last_read_timestamp).order_by('timestamp').first()
        first_unread_id = first_unread.id if first_unread else None
        
        # Mark group as read
        read_status.last_read_timestamp = timezone.now()
        read_status.save()
        
        messages = group.messages.all()
        chat_partner = None
        context_data = {'group': group, 'first_unread_id': first_unread_id}
    elif user_id:
        chat_partner = get_object_or_404(User, id=user_id)
        
        # Find first unread message
        first_unread = Message.objects.filter(sender=chat_partner, recipient=request.user, is_read=False).order_by('timestamp').first()
        first_unread_id = first_unread.id if first_unread else None
        
        # Mark messages as read
        Message.objects.filter(sender=chat_partner, recipient=request.user, is_read=False).update(is_read=True)
        
        messages = Message.objects.filter(
            (Q(sender=request.user) & Q(recipient=chat_partner)) |
            (Q(sender=chat_partner) & Q(recipient=request.user))
        ).order_by('timestamp')
        group = None
        context_data = {'chat_partner': chat_partner, 'first_unread_id': first_unread_id}
    else:
        return redirect('dashboard')

    if request.method == 'POST':
        content = request.POST.get('content')
        files = request.FILES.getlist('files')
        
        if content or files:
            msg = Message.objects.create(
                sender=request.user,
                group=group,
                recipient=chat_partner,
                content=content or ""
            )
            
            for f in files:
                MessageAttachment.objects.create(message=msg, file=f)
                
            context = {'message': msg, 'user': request.user}
            return render(request, 'chatbot_app/partials/message.html', context)

    # Sidebar context
    sidebar_context = get_sidebar_context(request)
    context_data.update(sidebar_context)
    context_data['chat_messages'] = messages
    
    return render(request, 'chatbot_app/chat.html', context_data)

@login_required
def get_messages(request, user_id=None, group_id=None):
    last_id = request.GET.get('last_id', 0)
    try:
        last_id = int(last_id)
    except ValueError:
        last_id = 0
    
    if group_id:
        group = get_object_or_404(ChatGroup, id=group_id)
        if request.user not in group.members.all():
            return HttpResponseForbidden()
        messages = group.messages.filter(id__gt=last_id).order_by('timestamp')
        
        # Update group read status if we are polling new messages
        if messages.exists():
            read_status, _ = GroupReadStatus.objects.get_or_create(user=request.user, group=group)
            read_status.last_read_timestamp = timezone.now()
            read_status.save()
    elif user_id:
        chat_partner = get_object_or_404(User, id=user_id)
        messages = Message.objects.filter(
            (Q(sender=request.user) & Q(recipient=chat_partner)) |
            (Q(sender=chat_partner) & Q(recipient=request.user))
        ).filter(id__gt=last_id).order_by('timestamp')
        
        # Mark these new messages as read if we are receiving them
        messages.filter(sender=chat_partner, recipient=request.user).update(is_read=True)
    else:
        return HttpResponse("")

    if not messages.exists():
        return HttpResponse("")

    return render(request, 'chatbot_app/partials/messages_list.html', {
        'chat_messages': messages, 
        'user': request.user
    })

@login_required
def create_group(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        member_ids = request.POST.getlist('members')
        
        if name:
            group = ChatGroup.objects.create(name=name, admin=request.user)
            group.members.add(request.user)
            
            for user_id in member_ids:
                try:
                    user = User.objects.get(id=user_id)
                    # Create invitation instead of adding directly
                    invitation = GroupInvitation.objects.create(
                        group=group,
                        invited_user=user,
                        invited_by=request.user
                    )
                    
                    # Generate confirmation link
                    confirm_url = request.build_absolute_uri(
                        reverse('confirm_group_invitation', args=[str(invitation.token)])
                    )
                    
                    # Send email
                    send_mail(
                        subject=f'Invitation to join {group.name}',
                        message=f'Hello {user.username},\n\n{request.user.username} has invited you to join the group "{group.name}".\n\nPlease click the link below to accept the invitation:\n{confirm_url}\n\nBest regards,\nSlackClone Team',
                        from_email='codeninjacare1@gmail.com',
                        recipient_list=[user.email],
                        fail_silently=False,
                    )
                except User.DoesNotExist:
                    pass
            
            return redirect('chat_group', group_id=group.id)
    
    context = get_sidebar_context(request)
    available_users = User.objects.exclude(id=request.user.id)
    context['available_users'] = available_users
    return render(request, 'chatbot_app/create_group.html', context)

@login_required
def delete_message(request, msg_id):
    if request.method == 'POST':
        msg = get_object_or_404(Message, id=msg_id)
        if msg.sender == request.user:
            msg.delete()
            return HttpResponse("")
        return HttpResponseForbidden("You can only delete your own messages")
    return HttpResponseForbidden()

@login_required
def edit_message(request, msg_id):
    msg = get_object_or_404(Message, id=msg_id)
    if msg.sender != request.user:
        return HttpResponseForbidden("You can only edit your own messages")

    if request.method == 'POST':
        content = request.POST.get('content')
        msg.content = content
        msg.save()
        return render(request, 'chatbot_app/partials/message.html', {'message': msg, 'user': request.user})
    
    return render(request, 'chatbot_app/partials/message_edit_form.html', {'message': msg, 'user': request.user})

@login_required
def get_message_partial(request, msg_id):
    msg = get_object_or_404(Message, id=msg_id)
    return render(request, 'chatbot_app/partials/message.html', {'message': msg, 'user': request.user})

@login_required
def edit_profile(request):
    profile, created = UserProfile.objects.get_or_create(user=request.user)
    if request.method == 'POST':
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        email = request.POST.get('email')
        avatar = request.FILES.get('avatar')

        user = request.user
        user.first_name = first_name
        user.last_name = last_name
        user.email = email
        user.save()

        if avatar:
            profile.avatar = avatar
        profile.save()
        return redirect('dashboard')

    context = get_sidebar_context(request)
    context['profile'] = profile
    return render(request, 'chatbot_app/edit_profile.html', context)

def confirm_group_invitation(request, token):
    invitation = get_object_or_404(GroupInvitation, token=token)
    
    if invitation.is_accepted:
        return redirect('chat_group', group_id=invitation.group.id)
    
    # Accept invitation
    invitation.is_accepted = True
    invitation.save()
    
    # Add user to group
    invitation.group.members.add(invitation.invited_user)
    
    # Ensure user is logged in as the invited user (security check or auto-login could be added here, 
    # but for now we assume they might need to login or are already logged in. 
    # If we want to strictly enforce it, we could check request.user == invitation.invited_user)
    
    return redirect('chat_group', group_id=invitation.group.id)

@login_required
def decline_group_invitation(request, token):
    invitation = get_object_or_404(GroupInvitation, token=token)
    if request.user != invitation.invited_user:
        return HttpResponseForbidden("This invitation is not for you.")
    
    invitation.delete()
    return redirect('dashboard')

@login_required
def add_group_member(request, group_id):
    group = get_object_or_404(ChatGroup, id=group_id)
    
    if request.user not in group.members.all():
        return HttpResponseForbidden("You must be a member of this group to add others")
        
    if request.method == 'POST':
        member_ids = request.POST.getlist('members')
        invite_email = request.POST.get('invite_email')
        
        # Handle checkbox selections
        for user_id in member_ids:
            try:
                user = User.objects.get(id=user_id)
                _send_invitation(request, group, user)
            except User.DoesNotExist:
                pass
        
        # Handle email invitation
        if invite_email:
            try:
                user = User.objects.get(email=invite_email)
                if user not in group.members.all():
                    _send_invitation(request, group, user)
                    from django.contrib import messages
                    messages.success(request, f"Invitation sent to {invite_email}")
                else:
                    from django.contrib import messages
                    messages.info(request, f"{invite_email} is already a member.")
            except User.DoesNotExist:
                from django.contrib import messages
                messages.error(request, f"User with email {invite_email} not found.")
                
        return redirect('chat_group', group_id=group.id)
        
    # Get users who are not members
    available_users = User.objects.exclude(id__in=group.members.values_list('id', flat=True))
    context = get_sidebar_context(request)
    context.update({'group': group, 'available_users': available_users})
    return render(request, 'chatbot_app/add_group_member.html', context)

def _send_invitation(request, group, user):
    invitation = GroupInvitation.objects.create(
        group=group,
        invited_user=user,
        invited_by=request.user
    )
    
    confirm_url = request.build_absolute_uri(
        reverse('confirm_group_invitation', args=[str(invitation.token)])
    )
    
    send_mail(
        subject=f'Invitation to join {group.name}',
        message=f'Hello {user.username},\n\n{request.user.username} has invited you to join the group "{group.name}".\n\nYou can accept this invitation in your Dashboard or by clicking the link below:\n{confirm_url}\n\nBest regards,\nSlackClone Team',
        from_email='codeninjacare1@gmail.com',
        recipient_list=[user.email],
        fail_silently=False,
    )
    from django.contrib import messages
    messages.success(request, f"Invitation sent to {user.email}. They can also accept it from their Dashboard.")

@login_required
def manage_group(request, group_id):
    group = get_object_or_404(ChatGroup, id=group_id)
    
    if request.user not in group.members.all():
        return HttpResponseForbidden("You are not a member of this group")

    if request.method == 'POST':
        if group.admin == request.user:
            name = request.POST.get('name')
            if name:
                group.name = name
                group.save()
        return redirect('manage_group', group_id=group.id)

    context = get_sidebar_context(request)
    context['group'] = group
    return render(request, 'chatbot_app/manage_group.html', context)

@login_required
def remove_group_member(request, group_id, user_id):
    group = get_object_or_404(ChatGroup, id=group_id)
    
    if group.admin != request.user:
        return HttpResponseForbidden("Only admin can remove members")
        
    if request.method == 'POST':
        user_to_remove = get_object_or_404(User, id=user_id)
        if user_to_remove != group.admin:
            group.members.remove(user_to_remove)
            
    return redirect('manage_group', group_id=group.id)

@login_required
def leave_group(request, group_id):
    group = get_object_or_404(ChatGroup, id=group_id)
    
    if request.method == 'POST':
        if request.user in group.members.all():
            group.members.remove(request.user)
            return redirect('dashboard')
            
    return redirect('chat_group', group_id=group.id)
@login_required
def get_unread_counts(request):
    # Update current user's last_seen
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    profile.last_seen = timezone.now()
    profile.save()

    users = User.objects.all()
    groups = request.user.chat_groups.all()
    unread_counts = {}
    
    for u in users:
        count = Message.objects.filter(sender=u, recipient=request.user, is_read=False).count()
        if count > 0:
            unread_counts[f"user_{u.id}"] = count
            
    for g in groups:
        read_status, _ = GroupReadStatus.objects.get_or_create(user=request.user, group=g)
        count = Message.objects.filter(group=g, timestamp__gt=read_status.last_read_timestamp).count()
        if count > 0:
            unread_counts[f"group_{g.id}"] = count
            
    # Include online status
    online_status = {}
    for u in users:
        profile = getattr(u, 'profile', None)
        online_status[u.id] = profile.is_currently_online if profile else False

    return JsonResponse({
        'unread_counts': unread_counts,
        'online_status': online_status
    })

@login_required
def group_details(request, group_id):
    group = get_object_or_404(ChatGroup, id=group_id)
    return render(request, 'chatbot_app/partials/group_details.html', {'group': group})
