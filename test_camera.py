"""Test the default laptop webcam with OpenCV.   Run:  python tools/test_camera.py   (press Q or Esc to quit)"""
import sys
import time

import cv2

MESSAGE = "Camera unavailable. Close Camera, Teams, Zoom, Chrome or other apps using the camera."


def open_camera(index=0):
    for backend in (None, getattr(cv2, "CAP_DSHOW", None)):
        cap = cv2.VideoCapture(index) if backend is None else cv2.VideoCapture(index, backend)
        if cap.isOpened():
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            for _ in range(10):
                ok, frame = cap.read()
                if ok and frame is not None:
                    return cap
                time.sleep(0.05)
        cap.release()
    return None


def main():
    index = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    cap = open_camera(index)
    if cap is None:
        print(MESSAGE)
        return 1
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    print(f"Camera {index} opened at {w}x{h}. Press Q or Esc to quit.")
    cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    fails, frames, t0 = 0, 0, time.time()
    while True:
        ok, frame = cap.read()
        if not ok or frame is None:
            fails += 1
            if fails > 30:
                print(MESSAGE)
                break
            continue
        fails = 0
        frame = cv2.flip(frame, 1)                       # mirror preview
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        for (x, y, fw, fh) in cascade.detectMultiScale(gray, 1.2, 5, minSize=(80, 80)):
            cv2.rectangle(frame, (x, y), (x + fw, y + fh), (0, 200, 0), 2)
            cv2.putText(frame, "Face Detected", (x, max(y - 8, 15)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 200, 0), 2)
        frames += 1
        fps = frames / max(time.time() - t0, 1e-6)
        cv2.putText(frame, f"{fps:.0f} FPS - Q to quit", (10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        cv2.imshow("Camera test", frame)
        if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
            break
    cap.release()
    cv2.destroyAllWindows()
    return 0


if __name__ == "__main__":
    sys.exit(main())
