def fuse_emotions(text_emotion, face_emotion):

    if text_emotion == face_emotion:
        return text_emotion

    negative = ["sadness","sad","fear","angry","anger","stress"]

    if text_emotion in negative and face_emotion in negative:
        return "distress"

    if text_emotion == "happy" and face_emotion == "sad":
        return "conflicted"

    if text_emotion == "sad" and face_emotion == "happy":
        return "masking"

    return text_emotion