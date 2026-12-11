"""
人脸引擎（OpenCV LBPH 方案）。

管线：
  原图 -> 灰度 + 直方图均衡 -> Haar 级联检测人脸 -> 裁剪对齐到固定尺寸
       -> LBPH 识别器 predict -> 人员标签 + 距离

LBPH（局部二值模式直方图）对光照变化和轻微姿态变化较鲁棒，
模型文件随 OpenCV 自带，无需联网下载，适合本地考勤场景。

人员新增/更新后调用 ``train_model`` 重新训练并持久化；
识别时调用 ``recognize``。
"""
import io
import os
from pathlib import Path

import cv2
import numpy as np

# 训练好的模型持久化路径（位于项目根目录）
BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_PATH = BASE_DIR / "trained_lbph.yml"

# 人脸归一化尺寸，训练与识别保持一致
FACE_SIZE = (200, 200)

_cascade = None


def _get_cascade():
    """懒加载 Haar 正脸级联分类器。"""
    global _cascade
    if _cascade is None:
        xml = os.path.join(
            cv2.data.haarcascades, "haarcascade_frontalface_default.xml"
        )
        _cascade = cv2.CascadeClassifier(xml)
    return _cascade


def _decode_gray(image_bytes):
    """字节 -> BGR 图像 + 灰度图。"""
    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:  # 极端格式兜底，交给 PIL
        from PIL import Image

        pil = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        img = cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return img, gray


def detect_face(image_bytes):
    """检测人脸并返回裁剪对齐后的灰度人脸。

    返回 (found, face_gray | None, box | None)；
    box 为 (x, y, w, h)。多人同框时取面积最大的一张。
    """
    _, gray = _decode_gray(image_bytes)
    eq = cv2.equalizeHist(gray)
    cas = _get_cascade()

    faces = cas.detectMultiScale(
        eq, scaleFactor=1.1, minNeighbors=5, minSize=(60, 60)
    )
    if len(faces) == 0:
        # 宽松参数再检一次，提高抓拍成功率
        faces = cas.detectMultiScale(
            eq, scaleFactor=1.05, minNeighbors=3, minSize=(40, 40)
        )
    if len(faces) == 0:
        return False, None, None

    x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
    face_gray = gray[y:y + h, x:x + w]
    face_gray = cv2.resize(face_gray, FACE_SIZE)
    return True, face_gray, (int(x), int(y), int(w), int(h))


def train_model():
    """基于全部已登记人员的照片训练 LBPH 并保存。

    返回 (成功训练人数, 失败列表[(姓名, 原因), ...])。
    """
    from .models import Person

    faces, labels, failed = [], [], []

    for person in Person.objects.exclude(photo=""):
        try:
            with open(person.photo.path, "rb") as f:
                raw = f.read()
        except Exception:
            failed.append((person.name, "照片读取失败"))
            continue

        ok, face_gray, _ = detect_face(raw)
        if not ok:
            failed.append((person.name, "照片中未检测到人脸"))
            continue

        faces.append(face_gray)
        labels.append(person.id)

    if not faces:
        if MODEL_PATH.exists():
            MODEL_PATH.unlink()
        return 0, failed

    model = cv2.face.LBPHFaceRecognizer_create(
        radius=1, neighbors=8, grid_x=8, grid_y=8
    )
    model.train(faces, np.array(labels, dtype=np.int32))
    model.save(str(MODEL_PATH))
    return len(set(labels)), failed


def _load_recognizer():
    """加载已训练模型；不存在则尝试现场训练。"""
    if not MODEL_PATH.exists():
        train_model()
    if not MODEL_PATH.exists():
        return None
    model = cv2.face.LBPHFaceRecognizer_create()
    model.read(str(MODEL_PATH))
    return model


def recognize(image_bytes):
    """识别人脸。

    返回字典：
      未检测到人脸: {"found": False}
      正常: {"found": True, "person_id": int|None,
             "distance": float|None, "box": tuple}
    distance 为 LBPH 距离，越小越相似。
    """
    ok, face_gray, box = detect_face(image_bytes)
    if not ok:
        return {"found": False}

    model = _load_recognizer()
    if model is None:
        return {"found": True, "person_id": None, "distance": None, "box": box}

    label, distance = model.predict(face_gray)
    return {
        "found": True,
        "person_id": int(label),
        "distance": float(distance),
        "box": box,
    }
