import cv2
import time


def stream_from_capture(cap):
    try:
        while True:
            start = time.time()

            success, frame = cap.read()
            if not success:
                break

            yield frame
            
            elapsed = time.time() - start
            time.sleep(max(0,(1 / 15) - elapsed))
    finally:
        cap.release()


def camera_stream():
    cap = cv2.VideoCapture(0)

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    cap.set(cv2.CAP_PROP_FPS, 15)

    yield from stream_from_capture(cap)

def file_stream(video_path):
    cap = cv2.VideoCapture(video_path)
    yield from stream_from_capture(cap)