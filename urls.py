from django.urls import path
from . import views
from .views import redirect_view
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [

    # 🔥 ADD THIS (CRITICAL)
    path('role-redirect/', views.role_redirect, name='role_redirect'),

    path("redirect/", redirect_view, name="redirect"),

    # HOME
    path('', views.home_view, name='home'),

    # DIARY
    path('diary/new/', views.index, name='index'),
    path('dashboard/', views.mood_dashboard, name='mood_dashboard'),
    path('suggestions/', views.suggestions_view, name='suggestions'),

    # DOCTOR
    path('book-doctor/', views.book_doctor, name='book_doctor'),
    path('register/', views.register, name='register'),

    # ENTRIES
    path('entries/', views.view_entries, name='view_entries'),
    path('entry/<int:pk>/', views.entry_detail, name='entry_detail'),
    path('delete/<int:pk>/', views.delete_entry, name='delete_entry'),

    # PARENT
    path('parent/', views.parent_dashboard, name='parent_dashboard'),
    path('parent/chat/', views.parent_chat, name='parent_chat'),
    path('parent/delete/', views.delete_parent_chats, name='delete_parent_chats'),

    # AI
    path('ai/fix-text/', views.fix_text_api, name='fix_text_api'),
    path('ai/translate/', views.translate_api, name='translate_api'),
    path("face-emotion/", views.face_emotion_api, name="face_emotion"),
]

urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)