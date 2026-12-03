import streamlit as st
import tempfile
import os
from PIL import Image
from face_processor import extract_source_face, process_video_with_face

# पेज कॉन्फ़िगरेशन (मोबाइल फ्रेंडली)
st.set_page_config(
    page_title="Private AI Video Studio",
    page_icon="🎬",
    layout="centered",
    initial_sidebar_state="collapsed"
)

# मोबाइल के लिए कस्टम आधुनिक CSS
st.markdown("""
    <style>
    .main {
        padding-top: 1rem;
        padding-bottom: 2rem;
    }
    .stButton>button {
        width: 100%;
        border-radius: 12px;
        height: 3.2em;
        font-weight: 600;
        background-color: #FF4B4B;
        color: white;
        border: none;
    }
    .stDownloadButton>button {
        width: 100%;
        border-radius: 12px;
        height: 3.2em;
        font-weight: 600;
        background-color: #00C853;
        color: white;
    }
    .box-card {
        background-color: #1E1E2E;
        padding: 16px;
        border-radius: 12px;
        border: 1px solid #333;
        margin-bottom: 16px;
    }
    </style>
""", unsafe_allow_html=True)

# --- 1. पासवर्ड सुरक्षा (Private Access) ---
# डिफ़ॉल्ट पासवर्ड "admin123" है। Streamlit Secrets में APP_PASSWORD सेट करके इसे बदल सकते हैं।
APP_PASSWORD = st.secrets.get("APP_PASSWORD", "admin123")

if "authenticated" not in st.session_state:
    st.session_state.authenticated = False

if not st.session_state.authenticated:
    st.title("🔒 Private AI Video Studio")
    st.write("यह ऐप केवल निजी इस्तेमाल के लिए सुरक्षित है।")
    pwd = st.text_input("पासवर्ड दर्ज करें:", type="password")
    if st.button("लॉगिन करें"):
        if pwd == APP_PASSWORD:
            st.session_state.authenticated = True
            st.rerun()
        else:
            st.error("❌ गलत पासवर्ड! कृपया पुनः प्रयास करें।")
    st.stop()

# --- 2. मुख्य एप्लिकेशन इंटरफ़ेस ---
st.title("🎬 Private AI Video Editor")
st.caption("OpenCV + MediaPipe + FFmpeg संचालित निजी वीडियो स्टूडियो")

# लॉगआउट बटन
with st.expander("⚙️ अकाउंट और जानकारी"):
    st.info("ℹ️ **तकनीकी जानकारी:** यह टूल वीडियो के हर फ्रेम में चेहरे की स्थिति (Position & Movement) को ट्रैक करके आपके द्वारा दिए गए चेहरे को स्मूथ ब्लेंडिंग के साथ ओवरले करता है और FFmpeg से मूल ऑडियो जोड़ता है।")
    if st.button("लॉगआउट करें"):
        st.session_state.authenticated = False
        st.rerun()

# चरण 1: फोटो अपलोड
st.subheader("1️⃣ चेहरा (Photo) अपलोड करें")
uploaded_photo = st.file_uploader("स्पष्ट सामने देखते हुए चेहरे की फोटो चुनें (JPG/PNG)", type=["jpg", "jpeg", "png"])

if uploaded_photo:
    img = Image.open(uploaded_photo)
    st.image(img, caption="अपलोड की गई फोटो", width=180)

# चरण 2: वीडियो अपलोड
st.subheader("2️⃣ वीडियो (Video) अपलोड करें")
uploaded_video = st.file_uploader("MP4 या MOV वीडियो चुनें (तेज़ प्रोसेसिंग के लिए 30 सेकंड तक का वीडियो बेहतर है)", type=["mp4", "mov", "avi"])

if uploaded_video:
    st.video(uploaded_video)

# चरण 3: सेटिंग्स और सहमति (Consent)
st.subheader("3️⃣ प्रोसेसिंग सेटिंग्स और सहमति")
blend_val = st.slider("चेहरे की ब्लेंडिंग तीव्रता (Opacity)", min_value=0.50, max_value=1.00, value=0.92, step=0.02)

consent_checked = st.checkbox(
    "✅ मैं पुष्टि करता/करती हूँ कि यह मेरा अपना चेहरा है या मैंने संबंधित व्यक्ति से इसकी स्पष्ट अनुमति (Consent) ली है, और इसका उपयोग केवल निजी/वैध कार्यों के लिए हो रहा है।"
)

# चरण 4: असली वीडियो प्रोसेसिंग
if st.button("🚀 वीडियो प्रोसेस शुरू करें"):
    if not uploaded_photo or not uploaded_video:
        st.warning("⚠️ कृपया पहले फोटो और वीडियो दोनों अपलोड करें।")
    elif not consent_checked:
        st.error("⚠️ आगे बढ़ने के लिए कृपया सहमति (Consent) बॉक्स पर टिक करें।")
    else:
        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                photo_path = os.path.join(temp_dir, "source_face.jpg")
                video_path = os.path.join(temp_dir, "input_video.mp4")
                output_path = os.path.join(temp_dir, "final_output.mp4")

                # फाइलें सेव करें
                with open(photo_path, "wb") as f:
                    f.write(uploaded_photo.getbuffer())
                with open(video_path, "wb") as f:
                    f.write(uploaded_video.getbuffer())

                status_text = st.empty()
                progress_bar = st.progress(0)

                status_text.text("🔍 फोटो में चेहरा खोजा जा रहा है...")
                source_face_crop = extract_source_face(photo_path)

                status_text.text("🎞️ वीडियो के सभी फ्रेम प्रोसेस हो रहे हैं (कृपया प्रतीक्षा करें)...")
                
                def update_progress(val):
                    progress_bar.progress(val)

                process_video_with_face(
                    video_path=video_path,
                    source_face_crop=source_face_crop,
                    output_path=output_path,
                    blend_strength=blend_val,
                    progress_callback=update_progress
                )

                status_text.text("✅ प्रोसेसिंग पूरी हो गई है!")
                
                # तैयार वीडियो को मेमोरी में सेव करें ताकि रीरन पर गायब न हो
                with open(output_path, "rb") as f:
                    st.session_state.processed_video = f.read()

        except Exception as e:
            st.error(f"❌ त्रुटि: {str(e)}")

# चरण 5: प्रीव्यू और MP4 डाउनलोड
if "processed_video" in st.session_state:
    st.markdown("---")
    st.subheader("🎉 तैयार वीडियो (Preview & Download)")
    st.video(st.session_state.processed_video)
    st.download_button(
        label="⬇️ MP4 वीडियो डाउनलोड करें",
        data=st.session_state.processed_video,
        file_name="private_ai_edited_video.mp4",
        mime="video/mp4"
    )
