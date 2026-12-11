"""
视图层：实现识别主线
登录 -> 人脸识别页 -> 打开摄像头 -> 抓拍 -> 后台比对 -> 显示结果 -> 写入记录
"""
import base64
import io

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse, HttpResponseBadRequest
from django.shortcuts import render, redirect

from . import face_engine
from .models import Person, RecognizeRecord


# --------------------------------------------------------------------------- #
# 1. 登录 / 退出
# --------------------------------------------------------------------------- #
def login_view(request):
    if request.user.is_authenticated:
        return redirect("recognize")

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect("recognize")
        messages.error(request, "用户名或密码错误")
    return render(request, "login.html")


def logout_view(request):
    logout(request)
    return redirect("login")


# --------------------------------------------------------------------------- #
# 2. 人脸识别页（打开摄像头 + 抓拍入口）
# --------------------------------------------------------------------------- #
@login_required
def recognize_view(request):
    total = Person.objects.count()
    return render(request, "recognize.html", {"registered_count": total})


# --------------------------------------------------------------------------- #
# 3. 后台比对：接收抓拍帧 -> 检测人脸 -> LBPH 识别 -> 落库 -> 返回结果
# --------------------------------------------------------------------------- #
@login_required
def compare_view(request):
    if request.method != "POST":
        return HttpResponseBadRequest("仅支持 POST")

    data_url = request.POST.get("image", "")
    if not data_url or "," not in data_url:
        return JsonResponse({"ok": False, "message": "未收到抓拍图片"})

    # 解析 data:image/png;base64,xxxx
    _, encoded = data_url.split(",", 1)
    try:
        image_bytes = base64.b64decode(encoded)
    except Exception:
        return JsonResponse({"ok": False, "message": "图片解码失败"})

    threshold = getattr(settings, "LBPH_DISTANCE_THRESHOLD", 80)

    # 3.1 检测 + LBPH 识别
    result = face_engine.recognize(image_bytes)

    # 3.2 未检测到人脸
    if not result.get("found"):
        record = RecognizeRecord.objects.create(
            result="no_face", confidence=0.0, message="未检测到人脸，请正对摄像头"
        )
        return JsonResponse({
            "ok": False, "stage": "no_face",
            "message": "未检测到人脸，请正对摄像头后重试。",
            "record_id": record.id,
        })

    distance = result.get("distance")
    person_id = result.get("person_id")

    # 距离换算为 0~1 的相似度，便于前端按百分比展示
    def to_confidence(d):
        if d is None:
            return 0.0
        return round(max(0.0, 1.0 - d / threshold), 4)

    # 3.3 命中：标签存在且距离在阈值内
    if person_id is not None and distance is not None and distance <= threshold:
        person = Person.objects.filter(id=person_id).first()
        if person is not None:
            confidence = to_confidence(distance)
            record = RecognizeRecord.objects.create(
                person=person,
                result="success",
                confidence=confidence,
                message=f"识别成功：{person.name}（距离 {distance:.1f}）",
            )
            return JsonResponse({
                "ok": True, "stage": "success",
                "matched": True,
                "person": {
                    "name": person.name,
                    "staff_no": person.staff_no,
                    "department": person.department,
                },
                "confidence": confidence,
                "distance": round(distance, 2),
                "message": f"识别成功：{person.name}",
                "record_id": record.id,
            })

    # 3.4 未匹配
    confidence = to_confidence(distance)
    record = RecognizeRecord.objects.create(
        result="unknown",
        confidence=confidence,
        message=f"人脸库中未找到匹配人员（最近距离 {distance:.1f}）"
        if distance is not None else "人脸库中未找到匹配人员",
    )
    return JsonResponse({
        "ok": True, "stage": "unknown",
        "matched": False,
        "confidence": confidence,
        "distance": round(distance, 2) if distance is not None else None,
        "message": "未在人脸库中匹配到人员。",
        "record_id": record.id,
    })


# --------------------------------------------------------------------------- #
# 4. 识别记录页
# --------------------------------------------------------------------------- #
@login_required
def records_view(request):
    records = RecognizeRecord.objects.select_related("person").all()[:100]
    return render(request, "records.html", {"records": records})


# --------------------------------------------------------------------------- #
# 5. 人员登记页（管理人脸库：录入姓名/工号/照片并生成模板）
# --------------------------------------------------------------------------- #
@login_required
def register_view(request):
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        staff_no = request.POST.get("staff_no", "").strip()
        department = request.POST.get("department", "").strip()
        photo = request.FILES.get("photo")

        if not name or not staff_no or not photo:
            messages.error(request, "姓名、工号、登记照片均为必填项")
            return redirect("register")

        person, created = Person.objects.get_or_create(
            staff_no=staff_no,
            defaults={"name": name, "department": department},
        )
        if not created:
            person.name = name
            person.department = department
        person.photo = photo
        person.save()

        # 重新训练 LBPH 模型，使新登记人员立即可以被识别
        trained_count, failed = face_engine.train_model()
        if failed:
            for pname, reason in failed:
                messages.warning(request, f"{pname}：{reason}")
        if trained_count:
            messages.success(request, f"已登记：{person.name}，模型已更新（共 {trained_count} 人可识别）")
        else:
            messages.error(request, "登记成功，但没有可用于训练的人脸照片")
        return redirect("register")

    persons = Person.objects.all()
    return render(request, "register.html", {"persons": persons})
