from django.urls import path
from django.conf import settings
from django.conf.urls.static import static
from django.urls import path
from .views import upload_file,get_invitation

from .views import (
    EventListView,
    EventCreateView,
    EventUpdateView,
    EventDeleteView,
    invite_list,
    resend_selected_invites,
    delete_selected_invites,
    mark_as_entered,
    upload_file_version_2,
    
)
urlpatterns = [
    path('', upload_file, name='upload_file'),
    path('get_invitation/<str:key>/', get_invitation, name='get_invitation'),
    path('events/', EventListView.as_view(), name='event-list'),          
    path('events/add/', EventCreateView.as_view(), name='event-add'),     
    path('events/<int:pk>/edit/', EventUpdateView.as_view(), name='event-edit'),  
    path('events/<int:pk>/delete/', EventDeleteView.as_view(), name='event-delete'), 
    path('invites/', invite_list, name='invite-list'),
    path('invites/resend/', resend_selected_invites, name='resend-selected-invites'),
    path('invites/delete-selected/', delete_selected_invites, name='delete-selected-invites'),
    path('invite/<int:invite_id>/mark-entered/', mark_as_entered, name='mark_as_entered'),
    path('upload_v2/', upload_file_version_2, name='upload_v2'),

]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)