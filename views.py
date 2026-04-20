from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Count
from django.db.models.functions import TruncDate, TruncWeek, TruncMonth
from django.core.serializers.json import DjangoJSONEncoder
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone
from datetime import timedelta
from twilio.rest import Client
import json
from .face_emotion import detect_face_emotion
from .forms import CustomUserCreationForm
from .models import DiaryEntry, ParentChat
import base64
import cv2
import numpy as np
from deepface import DeepFace
from django.views.decorators.csrf import csrf_exempt
from dairy.ai.emotion_model import predict_emotion
from dairy.gemini import generate_gemma_replay, call_gemini_raw
from dairy.gemmaLLM import fallback_gemma_reply, parent_supporter
from .emotion_fusion import fuse_emotions
from django.urls import path
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect



# =====================================================
# AUTH
# =====================================================
def redirect_view(request):
    return redirect("home")

def register(request):
    if request.method == "POST":
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("login")
    else:
        form = CustomUserCreationForm()
    return render(request, "registration/register.html", {"form": form})


@login_required
def role_redirect(request):
    if request.user.role == "child":
        return redirect("home")
    elif request.user.role == "parent":
        return redirect("parent_dashboard")
    return redirect("login")


# =====================================================
# SUGGESTIONS PAGE
# =====================================================

@login_required
def suggestions_view(request):
    latest_entry = DiaryEntry.objects.filter(
        user=request.user
    ).order_by("-created_at").first()

    ai_reply = ""
    suggestions_list = []

    if latest_entry:
        ai_reply = latest_entry.supportive_reply or ""
        try:
            suggestions_list = json.loads(latest_entry.suggestions or "[]")
        except Exception:
            suggestions_list = []

    return render(request, "dairy/suggestions.html", {
        "ai_reply": ai_reply,
        "suggestions_list": suggestions_list,
        "latest_entry": latest_entry,
    })


# =====================================================
# ALERT SYSTEM
# =====================================================

def send_parent_email(subject, message):
    try:
        send_mail(
            subject,
            message,
            settings.DEFAULT_FROM_EMAIL,
            [settings.EMAIL_HOST_USER],
            fail_silently=False,
        )
    except Exception as e:
        print("Email error:", e)


def send_parent_sms(message):
    try:
        client = Client(
            settings.TWILIO_ACCOUNT_SID,
            settings.TWILIO_AUTH_TOKEN
        )
        client.messages.create(
            body=message,
            from_=settings.TWILIO_PHONE_NUMBER,
            to=settings.PARENT_PHONE_NUMBER
        )
    except Exception as e:
        print("SMS error:", e)


def check_emotion_alert(user):
    today = timezone.now().date()

    last_entries = DiaryEntry.objects.filter(
        user=user,
        created_at__date__gte=today - timedelta(days=5)
    ).order_by("-created_at")

    sadness_days = 0

    for entry in last_entries:
        if entry.detected_emotion == "sadness":
            sadness_days += 1
        else:
            break

    if sadness_days >= 5:
        send_parent_email(
            "Severe Emotional Alert",
            f"{user.username} sad for {sadness_days} consecutive days."
        )
        send_parent_sms(
            f"Emergency: {user.username} sad for {sadness_days} days."
        )
        user.high_alert_until = timezone.now() + timedelta(hours=24)
        user.save()
        return "HIGH"

    if sadness_days >= 3:
        send_parent_email(
            "Emotional Alert",
            f"{user.username} sad for {sadness_days} consecutive days."
        )
        send_parent_sms(
            f"Alert: {user.username} sad for {sadness_days} days."
        )
        return "LOW"

    return "NONE"


# =====================================================
# STABILITY SCORE
# =====================================================

def calculate_stability(user):
    last_week = DiaryEntry.objects.filter(
        user=user,
        created_at__gte=timezone.now() - timedelta(days=7)
    )

    if not last_week.exists():
        return 100

    negative = last_week.filter(
        detected_emotion__in=["sadness", "anger", "fear", "stress"]
    ).count()

    total = last_week.count()
    score = 100 - int((negative / total) * 100)

    return max(score, 0)


# =====================================================
# CHILD DIARY
# =====================================================

@login_required
def home_view(request):
    entries = DiaryEntry.objects.filter(user=request.user)
    stability_score = calculate_stability(request.user)

    return render(request, "dairy/home.html", {
        "entries": entries,
        "stability_score": stability_score
    })


@login_required
def index(request):

    if request.method == "POST":

        text = request.POST.get("text", "").strip()

        if not text:
            return render(request, "dairy/index.html", {
                "error": "Write something first."
            })

        # TEXT EMOTION
        try:
            emotion, confidence = predict_emotion(text)

            if confidence < 0.60:
                emotion = "neutral"
        except Exception:
            emotion, confidence = "neutral", 0.5


        # FACE EMOTION
        try:
            face_emotion, face_conf = detect_face_emotion()
        except Exception:
            face_emotion, face_conf = "neutral", 0


        # MULTIMODAL EMOTION FUSION
        final_emotion = fuse_emotions(emotion, face_emotion)


        # AI RESPONSE
        ai_data = None

        try:
            ai_data, _ = generate_gemma_replay(text)
        except Exception:
            pass

        if not ai_data:
            try:
                ai_data = fallback_gemma_reply(text)
            except Exception:
                pass

        if not isinstance(ai_data, dict):
            ai_data = {
                "analysis": "",
                "supportive_response": "Take care of yourself. You are not alone.",
                "suggestions": []
            }


        # SAVE ENTRY
        DiaryEntry.objects.create(

            user=request.user,
            text=text,

            detected_emotion=emotion,
            emotion_confidence=confidence,

            face_emotion=face_emotion,
            face_confidence=face_conf,

            final_emotion=final_emotion,

            emotion_analysis=ai_data.get("analysis", ""),
            supportive_reply=ai_data.get("supportive_response", ""),
            suggestions=json.dumps(ai_data.get("suggestions", []))
        )


        request.session["alert_level"] = check_emotion_alert(request.user)
        request.session["stability_score"] = calculate_stability(request.user)


        return redirect("suggestions")


    return render(request, "dairy/index.html")

@login_required
def view_entries(request):
    entries = DiaryEntry.objects.filter(
        user=request.user
    ).order_by("-created_at")

    return render(request, "dairy/entries.html", {"entries": entries})


@login_required
def entry_detail(request, pk):
    entry = get_object_or_404(DiaryEntry, pk=pk, user=request.user)
    return render(request, "dairy/entry_detail.html", {"entry": entry})


@login_required
def delete_entry(request, pk):
    entry = get_object_or_404(DiaryEntry, pk=pk, user=request.user)
    entry.delete()
    return redirect("view_entries")


# =====================================================
# DASHBOARD
# =====================================================

@login_required
def mood_dashboard(request):
    alert_level = request.session.pop("alert_level", "NONE")
    stability_score = request.session.pop(
        "stability_score",
        calculate_stability(request.user)
    )

    consult_doctor = False
    if hasattr(request.user, "high_alert_until") and request.user.high_alert_until:
        if request.user.high_alert_until > timezone.now():
            consult_doctor = True
        else:
            request.user.high_alert_until = None
            request.user.save()

    filter_type = request.GET.get("filter", "daily")

    trunc_map = {
        "daily": TruncDate("created_at"),
        "weekly": TruncWeek("created_at"),
        "monthly": TruncMonth("created_at"),
    }

    trunc = trunc_map.get(filter_type, TruncDate("created_at"))

    data = (
        DiaryEntry.objects
        .filter(user=request.user)
        .annotate(period=trunc)
        .values("period", "detected_emotion")
        .annotate(count=Count("id"))
        .order_by("period")
    )

    chart_data = json.dumps(list(data), cls=DjangoJSONEncoder)

    return render(request, "dairy/dashboard.html", {
        "chart_data": chart_data,
        "alert_level": alert_level,
        "stability": stability_score,
        "consult_doctor": consult_doctor,
    })


# =====================================================
# BOOK DOCTOR
# =====================================================

@login_required
def book_doctor(request):
    if request.method == "POST":
        name = request.POST.get("name")
        phone = request.POST.get("phone")
        issue = request.POST.get("issue")

        if not name or not phone or not issue:
            messages.error(request, "All fields are required.")
            return redirect("book_doctor")

        try:
            send_mail(
                "Doctor Appointment Request",
                f"""
User: {request.user.username}
Name: {name}
Phone: {phone}
Issue: {issue}
                """,
                settings.DEFAULT_FROM_EMAIL,
                [settings.EMAIL_HOST_USER],
                fail_silently=False,
            )

            messages.success(request, "Request submitted successfully.")
            return redirect("mood_dashboard")

        except Exception:
            messages.error(request, "Failed to send request.")
            return redirect("book_doctor")

    return render(request, "dairy/book_doctor.html")


# =====================================================
# AI FIX API
# =====================================================

@csrf_exempt
def fix_text_api(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            text = data.get("text", "").strip()

            if not text:
                return JsonResponse({"error": "Empty text"}, status=400)

            prompt = f"""
Fix grammar and spelling.
Preserve language.
Return only corrected text.

{text}
"""

            fixed = call_gemini_raw(prompt).strip()

            return JsonResponse({"fixed_text": fixed})

        except Exception as e:
            print("Fix error:", e)
            return JsonResponse({"error": "AI failed"}, status=500)
@csrf_exempt
def translate_api(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            text = data.get("text", "").strip()

            if not text:
                return JsonResponse({"error": "Empty text"}, status=400)

            translated = call_gemini_raw(
                f"Translate this to English:\n{text}"
            )

            return JsonResponse({"translated_text": translated.strip()})

        except Exception as e:
            print("Translate error:", e)
            return JsonResponse({"error": "Translation failed"}, status=500)
# =====================================================
# PARENT SYSTEM
# =====================================================

@login_required
def parent_dashboard(request):
    if request.user.role != "parent":
        return redirect("home")
    return render(request, "parent/dashboard.html")


@login_required
def parent_chat(request):
    if request.user.role != "parent":
        return redirect("home")

    chats = ParentChat.objects.filter(parent=request.user)

    if request.method == "POST":
        text = request.POST.get("text", "").strip()
        if text:
            try:
                ai_reply = parent_supporter(text, "")
            except Exception:
                ai_reply = "I'm here to support you."

            ParentChat.objects.create(
                parent=request.user,
                message=text,
                ai_reply=ai_reply
            )
        return redirect("parent_chat")

    return render(request, "parent/chat.html", {"chats": chats})

@csrf_exempt
def face_emotion_api(request):

    if request.method == "POST":

        try:
            data = json.loads(request.body)

            image_data = data["image"]
            image_data = image_data.split(",")[1]

            # 🔥 Decode image
            img_bytes = base64.b64decode(image_data)
            np_arr = np.frombuffer(img_bytes, np.uint8)
            img = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

            # 🔥 Convert to grayscale
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

            # 🔥 Load face detector
            face_cascade = cv2.CascadeClassifier(
                cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
            )

            faces = face_cascade.detectMultiScale(gray, 1.3, 5)

            if len(faces) == 0:
                return JsonResponse({"emotion": "No face"})

            # 🔥 Crop first face
            (x, y, w, h) = faces[0]
            face_img = img[y:y+h, x:x+w]

            # 🔥 Resize (important for accuracy)
            face_img = cv2.resize(face_img, (224, 224))

            # 🔥 Emotion detection
            result = DeepFace.analyze(
                face_img,
                actions=["emotion"],
                enforce_detection=False
            )

            emotion = result[0]["dominant_emotion"]

            return JsonResponse({"emotion": emotion})

        except Exception as e:
            print("Face emotion error:", e)
            return JsonResponse({"emotion": "Error"})

@login_required
def delete_parent_chats(request):
    if request.user.role != "parent":
        return redirect("home")

    ParentChat.objects.filter(parent=request.user).delete()
    return redirect("parent_chat")