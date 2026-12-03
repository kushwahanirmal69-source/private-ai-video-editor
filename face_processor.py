import cv2
import mediapipe as mp
import numpy as np
import subprocess
import os

def create_feathered_mask(width, height):
    """चेहरे के किनारों को स्मूथ (Blend) करने के लिए अंडाकार मास्क बनाता है।"""
    mask = np.zeros((height, width), dtype=np.float32)
    center = (width // 2, height // 2)
    axes = (int(width * 0.45), int(height * 0.48))
    cv2.ellipse(mask, center, axes, 0, 0, 360, 1.0, -1)
    # किनारों को धुंधला (Blur) करें ताकि कटआउट न दिखे
    blur_size = max(15, (min(width, height) // 5) | 1)
    mask = cv2.GaussianBlur(mask, (blur_size, blur_size), 0)
    return mask

def extract_source_face(image_path):
    """अपलोड की गई फोटो से चेहरे का हिस्सा निकालता है।"""
    img = cv2.imread(image_path)
    if img is None:
        raise ValueError("फोटो पढ़ने में समस्या हुई।")

    mp_face_detection = mp.solutions.face_detection
    with mp_face_detection.FaceDetection(model_selection=1, min_detection_confidence=0.5) as face_detection:
        rgb_img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        results = face_detection.process(rgb_img)

        if not results.detections:
            raise ValueError("अपलोड की गई फोटो में कोई चेहरा नहीं मिला। कृपया स्पष्ट चेहरे वाली फोटो चुनें।")

        # पहला मुख्य चेहरा लें
        detection = results.detections[0]
        bbox = detection.location_data.relative_bounding_box
        ih, iw, _ = img.shape

        # थोड़ा मार्जिन (Padding) जोड़ें ताकि पूरा चेहरा कवर हो
        pad_w = int(bbox.width * iw * 0.15)
        pad_h = int(bbox.height * ih * 0.20)

        x = max(0, int(bbox.xmin * iw) - pad_w)
        y = max(0, int(bbox.ymin * ih) - pad_h)
        w = min(iw - x, int(bbox.width * iw) + 2 * pad_w)
        h = min(ih - y, int(bbox.height * ih) + 2 * pad_h)

        face_crop = img[y:y+h, x:x+w]
        return face_crop

def process_video_with_face(video_path, source_face_crop, output_path, blend_strength=0.90, progress_callback=None):
    """वीडियो के सभी फ्रेम में चेहरे को ट्रैक करके नया चेहरा ब्लेंड करता है और FFmpeg से ऑडियो जोड़ता है।"""
    temp_video_path = output_path.replace(".mp4", "_temp_no_audio.mp4")

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise ValueError("वीडियो फाइल खुल नहीं सकी।")

    fps = cap.get(cv2.CAP_PROP_FPS)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(temp_video_path, fourcc, fps, (width, height))

    mp_face_detection = mp.solutions.face_detection
    frame_count = 0

    with mp_face_detection.FaceDetection(model_selection=1, min_detection_confidence=0.5) as face_detection:
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break

            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = face_detection.process(rgb_frame)

            if results.detections:
                for detection in results.detections:
                    bbox = detection.location_data.relative_bounding_box
                    
                    pad_w = int(bbox.width * width * 0.15)
                    pad_h = int(bbox.height * height * 0.20)

                    x = max(0, int(bbox.xmin * width) - pad_w)
                    y = max(0, int(bbox.ymin * height) - pad_h)
                    w = min(width - x, int(bbox.width * width) + 2 * pad_w)
                    h = min(height - y, int(bbox.height * height) + 2 * pad_h)

                    if w > 10 and h > 10:
                        # सोर्स चेहरे को वीडियो के चेहरे के आकार में रीसाइज़ करें
                        resized_face = cv2.resize(source_face_crop, (w, h), interpolation=cv2.INTER_AREA)
                        
                        # स्मूथ ब्लेंडिंग के लिए मास्क बनाएं
                        mask = create_feathered_mask(w, h) * blend_strength
                        mask_3ch = np.dstack([mask, mask, mask])

                        # वीडियो के हिस्से और नए चेहरे को आपस में मिलाएं (Blend)
                        roi = frame[y:y+h, x:x+w].astype(np.float32)
                        blended = (resized_face.astype(np.float32) * mask_3ch) + (roi * (1.0 - mask_3ch))
                        frame[y:y+h, x:x+w] = blended.astype(np.uint8)

            out.write(frame)
            frame_count += 1
            if progress_callback and total_frames > 0:
                progress_callback(min(frame_count / total_frames, 1.0))

    cap.release()
    out.release()

    # FFmpeg का उपयोग करके मूल वीडियो का ऑडियो जोड़ें और H.264 (मोबाइल फ्रेंडली MP4) में कन्वर्ट करें
    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-i", temp_video_path,
        "-i", video_path,
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "23",
        "-c:a", "aac",
        "-map", "0:v:0",
        "-map", "1:a:0?",
        "-shortest",
        output_path
    ]

    subprocess.run(ffmpeg_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    if os.path.exists(temp_video_path):
        os.remove(temp_video_path)

    return output_path
