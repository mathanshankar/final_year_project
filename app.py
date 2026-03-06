import eventlet

eventlet.monkey_patch()

from pathlib import Path
import uuid
import cv2
import time
from flask import Flask, render_template, Response, request, jsonify
from flask_socketio import SocketIO
from werkzeug.utils import secure_filename

from utils.video import camera_stream, file_stream
from utils.detector import detect_object
from utils.morse import text_to_morse

app = Flask(__name__)
socketio = SocketIO(app, async_mode="eventlet")

MAX_FPS = 12
DETECT_EVERY_N_FRAMES = 6
JPEG_QUALITY = 70
UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

last_label = None
last_morse = None
last_bbox = None
caption_mode = "text"
source_mode = "webcam"
source_file = None


def reset_detection_state():
     global last_label, last_morse, last_bbox

     last_label = None
     last_morse = None
     last_bbox = None


def current_caption_values():
	label = last_label or "Detecting..."
	morse = last_morse or ""
	
	if caption_mode == "morse":
		return "Morse Code:", morse, (0, 255, 255)
		
	return "Detected Object:", label, (0,255,0)


def draw_detection_box(frame):
     if last_bbox is None:
          return
     
     x1, y1, x2, y2 = map(int, last_bbox)
     cv2.rectangle(frame, (x1, y1), (x2, y2), (0,255, 0), 2)


def selected_stream():
     if source_mode == "upload" and source_file:
          return file_stream(str(source_file))
     
     return camera_stream()


def generate_frames():
    global last_label, last_morse, last_bbox

    frame_count = 0

    for frame in selected_stream():
        start_time = time.time()
        frame_count += 1

        if frame_count % DETECT_EVERY_N_FRAMES == 0:
            detected_label, bbox = detect_object(frame)
            if detected_label and bbox is not None:
                last_label = detected_label
                last_morse = text_to_morse(detected_label)
                last_bbox = bbox

                socketio.emit(
                    "update_caption",
                    {"label": last_label, "morse": last_morse}
                )
            else:
                 last_bbox = None

        title, value, color = current_caption_values()
        h, w, _ = frame.shape

        draw_detection_box(frame)

        cv2.rectangle(frame, (0, h - 70), (w, h), (0, 0 , 0), -1)

        cv2.putText(
            frame,
            title,
            (20, h - 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (255, 255, 255),
            2,
        )
        cv2.putText(
            frame,
            value,
            (260, h - 30),
            cv2.FONT_HERSHEY_SIMPLEX, 
            0.7,
            color,
            2,
        )

        _, buffer = cv2.imencode(
            ".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY]
        )

        yield (
            b"--frame\r\n"
            b"Content-Type: image/jpeg\r\n\r\n" +
            buffer.tobytes() +
            b"\r\n"
        )

        elapsed = time.time() - start_time
        time.sleep(max(0, (1 / MAX_FPS) - elapsed))


@socketio.on("set_caption_mode")
def set_caption_mode(data):
     global caption_mode

     requested_mode = (data or {}).get("mode", "text")
     caption_mode = "morse" if requested_mode == "morse" else "text"


@app.route("/")
def index():
    return render_template("index.html")


@app.post("/set_source")
def set_source():
     global source_mode, source_file

     mode = request.form.get("mode", "webcam")

     if mode == "upload":
          file = request.files.get("video_file")
          if file is None or file.filename == "":
               return jsonify({"ok": False, "error": "Please choose a video file."}), 400
          
          filename = secure_filename(file.filename)
          if not filename:
               return jsonify({"ok": False, "error": "Invalid file name."}), 400
          
          file_ext = Path(filename).suffix.lower()
          if file_ext not in {".mp4", ".mov", ".avl", ".mkv"}:
               return jsonify({"ok": False, "error": "Unsupported video format."}), 400
          
          UPLOAD_DIR.mkdir(exist_ok=True)
          save_path= UPLOAD_DIR /f"{uuid.uuid4().hex}_{filename}"
          file.save(save_path)

          if source_file and source_file.exist():
               source_file.unlink(missing_ok=True)

               source_file = save_path
               source_mode = "upload"
               reset_detection_state()
               return jsonify({"ok": True})
          
          source_mode = "webcam"
          reset_detection_state()
          return jsonify({"ok": True})
     
          
@app.route("/video_feed")
def video_feed():
    return Response(
        generate_frames(),
        mimetype="multipart/x-mixed-replace; boundary=frame"
    )


if __name__ == "__main__":
    socketio.run(app, host="0.0.0.0", debug=False)