"""数据模型：注册人员、人脸特征、识别记录。"""
import json

from django.db import models


class Person(models.Model):
    """已注册的人员（人脸库）。"""

    name = models.CharField("姓名", max_length=50)
    staff_no = models.CharField("工号", max_length=30, unique=True)
    department = models.CharField("部门", max_length=50, blank=True)
    photo = models.ImageField("登记照片", upload_to="registered/", blank=True, null=True)
    created_at = models.DateTimeField("登记时间", auto_now_add=True)

    class Meta:
        verbose_name = "注册人员"
        verbose_name_plural = "注册人员"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name}({self.staff_no})"


class FaceTemplate(models.Model):
    """人脸特征模板。

    feature 以 JSON 字符串保存归一化后的特征向量，便于在无第三方
    深度学习依赖时做演示；接入真实模型后可替换为向量字段。
    """

    person = models.OneToOneField(
        Person, on_delete=models.CASCADE, related_name="template"
    )
    feature = models.TextField("特征向量(JSON)")
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    def set_feature(self, vector):
        self.feature = json.dumps(list(vector))

    def get_feature(self):
        return json.loads(self.feature)

    def __str__(self):
        return f"模板-{self.person.name}"


class RecognizeRecord(models.Model):
    """识别记录：每一次抓拍比对结果都会落库。"""

    RESULT_CHOICES = [
        ("success", "识别成功"),
        ("unknown", "未匹配"),
        ("no_face", "未检测到人脸"),
    ]

    person = models.ForeignKey(
        Person, on_delete=models.SET_NULL, null=True, blank=True,
        verbose_name="匹配人员",
    )
    result = models.CharField("结果", max_length=10, choices=RESULT_CHOICES)
    confidence = models.FloatField("置信度", default=0.0)
    snapshot = models.ImageField("抓拍照片", upload_to="snapshots/", blank=True, null=True)
    message = models.CharField("说明", max_length=200, blank=True)
    created_at = models.DateTimeField("记录时间", auto_now_add=True)

    class Meta:
        verbose_name = "识别记录"
        verbose_name_plural = "识别记录"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_result_display()} - {self.created_at:%Y-%m-%d %H:%M}"
