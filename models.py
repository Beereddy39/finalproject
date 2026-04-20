from django.db import models
from django.contrib.auth.models import AbstractUser
from django.conf import settings
from django.utils import timezone


# =====================================================
# Custom User Model
# =====================================================

class User(AbstractUser):

    ROLE_CHOICES = [
        ("child", "Child"),
        ("parent", "Parent"),
    ]

    role = models.CharField(
        max_length=10,
        choices=ROLE_CHOICES,
        default="child",
        db_index=True
    )
    high_alert_until = models.DateTimeField(null=True, blank=True)

    # Optional: Link child to parent
    parent = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        limit_choices_to={"role": "parent"},
        related_name="children"
    )

    def __str__(self):
        return f"{self.username} ({self.role})"


# =====================================================
# Diary Entries (Core AI Emotional Data)
# =====================================================

class DiaryEntry(models.Model):

    EMOTION_CHOICES = [
        ("joy", "Joy"),
        ("sadness", "Sadness"),
        ("anger", "Anger"),
        ("fear", "Fear"),
        ("stress", "Stress"),
        ("neutral", "Neutral"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="entries"
    )

    text = models.TextField()

    # AI output
    detected_emotion = models.CharField(
        max_length=20,
        choices=EMOTION_CHOICES,
        db_index=True
    )

    emotion_confidence = models.FloatField(default=0.0)

    emotion_analysis = models.TextField(
        help_text="AI explanation of detected emotion"
    )

    supportive_reply = models.TextField(
        help_text="AI emotional support response"
    )

    suggestions = models.TextField(
        help_text="AI wellbeing tips and actions"
    )
    face_emotion = models.CharField(max_length=50, null=True, blank=True)
    face_confidence = models.FloatField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    final_emotion = models.CharField(max_length=50, null=True, blank=True)
    
    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["created_at"]),
            models.Index(fields=["detected_emotion"]),
            models.Index(fields=["user", "created_at"]),
        ]

    def __str__(self):
        return f"{self.user.username} | {self.detected_emotion} | {self.created_at:%Y-%m-%d}"


# =====================================================
# Emotion Alert System (Level 1 & Level 2)
# =====================================================

class EmotionAlert(models.Model):

    ALERT_LEVELS = [
        ("LOW", "Level 1 - 3 Day Sadness"),
        ("HIGH", "Level 2 - 5 Day Severe Sadness"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="emotion_alerts"
    )

    alert_level = models.CharField(
        max_length=10,
        choices=ALERT_LEVELS,
        db_index=True
    )

    triggered_on = models.DateTimeField(default=timezone.now)

    resolved = models.BooleanField(default=False)

    class Meta:
        ordering = ["-triggered_on"]
        indexes = [
            models.Index(fields=["alert_level"]),
            models.Index(fields=["user", "triggered_on"]),
        ]

    def __str__(self):
        return f"{self.user.username} - {self.alert_level}"


# =====================================================
# Emotional Stability Score Tracking
# =====================================================

class EmotionalMetrics(models.Model):

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="emotional_metrics"
    )

    stability_score = models.FloatField(default=1.0)

    last_updated = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username} Stability: {self.stability_score}"


# =====================================================
# Parent AI Chat System
# =====================================================

class ParentChat(models.Model):

    parent = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="parent_chats"
    )

    related_entry = models.ForeignKey(
        DiaryEntry,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        help_text="Diary entry this chat is about"
    )

    message = models.TextField()
    ai_reply = models.TextField()

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.parent.username} chat @ {self.created_at:%Y-%m-%d %H:%M}"
