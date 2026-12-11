"""app 路由：五个页面对应的入口与接口。"""
from django.urls import path

from . import views

# 不使用命名空间，模板中 {% url 'login' %} 可直接反解。
urlpatterns = [
    # 1. 登录 / 退出
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),

    # 2. 人脸识别页（摄像头 + 抓拍）
    path("recognize/", views.recognize_view, name="recognize"),

    # 3. 后台比对接口（抓拍帧上传 -> 比对 -> 落库）
    path("api/compare/", views.compare_view, name="compare"),

    # 4. 识别记录
    path("records/", views.records_view, name="records"),

    # 5. 人员登记（人脸库维护）
    path("register/", views.register_view, name="register"),
]
