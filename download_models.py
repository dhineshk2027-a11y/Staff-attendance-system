"""Download optional model files into assets/models (needs Internet).   Run:  python tools/download_models.py

 - MobileNet-SSD (object detection):  MobileNetSSD_deploy.prototxt / .caffemodel
 - Haar face cascade (only needed where cv2.data is unavailable, e.g. Android)
"""
import os
import shutil
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEST = os.path.join(ROOT, "assets", "models")
FILES = {
    "MobileNetSSD_deploy.prototxt":
        "https://raw.githubusercontent.com/chuanqi305/MobileNet-SSD/master/deploy.prototxt",
    "MobileNetSSD_deploy.caffemodel":
        "https://github.com/chuanqi305/MobileNet-SSD/raw/master/mobilenet_iter_73000.caffemodel",
    "haarcascade_frontalface_default.xml":
        "https://raw.githubusercontent.com/opencv/opencv/4.x/data/haarcascades/haarcascade_frontalface_default.xml",
}


def main():
    os.makedirs(DEST, exist_ok=True)
    try:                                   # prefer the cascade shipped with opencv-python (no download)
        import cv2
        src = os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml")
        if os.path.isfile(src):
            shutil.copy(src, DEST)
            print("copied haarcascade_frontalface_default.xml from opencv-python")
            FILES.pop("haarcascade_frontalface_default.xml")
    except Exception:
        pass
    bad = 0
    for name, url in FILES.items():
        target = os.path.join(DEST, name)
        if os.path.isfile(target) and os.path.getsize(target) > 1000:
            print(f"ok      {name} (already present)")
            continue
        try:
            print(f"fetch   {name} ...")
            urllib.request.urlretrieve(url, target)
            print(f"ok      {name} ({os.path.getsize(target) // 1024} KB)")
        except Exception as exc:
            bad += 1
            print(f"FAILED  {name}: {exc}\n        Download it manually from {url} into {DEST}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
