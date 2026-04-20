from django.conf import settings
import google.generativeai as genai
import json

# ✅ सही configuration
genai.configure(api_key=settings.GOOGLE_API_KEY)

# ✅ create model
model = genai.GenerativeModel("gemini-1.5-flash")


# ==========================================
# TEXT CORRECTION FUNCTION
# ==========================================
def call_gemini_raw(text):
    try:
        response = model.generate_content(
            f"""
Correct grammar, spelling, and sentence clarity.
Preserve original language.
Return only corrected sentence.

Sentence:
{text}
"""
        )

        return response.text.strip()

    except Exception as e:
        print("Fix AI failed:", e)
        return text


# ==========================================
# DIARY EMOTION + SUPPORT FUNCTION
# ==========================================
def generate_gemma_replay(diary_input):
    try:
        response = model.generate_content(
            f"""
You are a multilingual emotional support assistant.

Respond ONLY in the same language as the diary.
Output valid JSON only.

JSON format:
{{
 "emotion":"string",
 "analysis":"string",
 "supportive_response":"string",
 "suggestions":[
   {{"type":"quote","text":"string"}},
   {{"type":"self-care","text":"string"}},
   {{"type":"journal-prompt","text":"string"}}
 ]
}}

Diary:
{diary_input}
"""
        )

        data = json.loads(response.text.strip())
        return data, data.get("emotion", "neutral")

    except Exception as e:
        print("Gemini diary error:", e)
        return None, None