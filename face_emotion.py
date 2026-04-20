from deepface import DeepFace
import cv2
import tempfile

def detect_face_emotion():

    cap = cv2.VideoCapture(0)

    while True:
        ret, frame = cap.read()

        if not ret:
            break

        cv2.imshow("Face Emotion Detection - Press SPACE to capture", frame)

        key = cv2.waitKey(1)

        # Press SPACE to capture image
        if key == 32:
            break

    cap.release()
    cv2.destroyAllWindows()

    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".jpg")
    cv2.imwrite(temp_file.name, frame)

    try:
        result = DeepFace.analyze(
            img_path=temp_file.name,
            actions=['emotion'],
            enforce_detection=False
        )

        emotion = result[0]['dominant_emotion']
        confidence = result[0]['emotion'][emotion]

        return emotion, confidence

    except Exception:
        return "neutral", 0