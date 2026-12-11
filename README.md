# 人脸考勤系统（Django + OpenCV）

一个基于 **Django + OpenCV** 的简易人脸识别考勤系统。单进程即可运行，
通过浏览器调用摄像头完成人脸抓拍，后台使用 LBPH 算法进行身份识别，
并将每一次识别结果自动写入记录。

## 识别主线

```
登录 → 人脸识别页 → 打开摄像头 → 抓拍 → 后台比对 → 显示结果 → 写入记录
```

## 特性

- 浏览器原生 `getUserMedia` 调用摄像头，Canvas 实时抓拍，无需插件
- OpenCV Haar 级联检测人脸并自动裁剪、对齐，去除背景干扰
- LBPH 人脸识别器，对光照变化和轻微姿态变化较鲁棒
- 每次识别（成功 / 未匹配 / 未检测到人脸）都会落库归档
- 内置人员登记页，上传照片即可自动训练，无需手动跑脚本
- 提供 Django Admin 后台，方便管理人员与记录

## 技术栈

| 模块 | 技术 |
| --- | --- |
| Web 框架 | Django 5.x |
| 人脸检测 | OpenCV Haar Cascade |
| 人脸识别 | OpenCV LBPH（`cv2.face.LBPHFaceRecognizer`） |
| 图像处理 | OpenCV、Pillow |
| 数据库 | SQLite（开发环境，可按需切换） |
| 前端 | 原生 HTML / CSS / JavaScript |

## 项目结构

```
face/
├── manage.py                     # Django 管理入口
├── requirements.txt              # 依赖清单
├── face/                         # 项目配置包
│   ├── settings.py               # 全局配置（含识别阈值）
│   ├── urls.py                   # 根路由
│   ├── wsgi.py / asgi.py         # 部署入口
├── faceapp/                      # 主应用
│   ├── models.py                 # Person / RecognizeRecord 模型
│   ├── views.py                  # 登录、识别、比对、登记、记录视图
│   ├── face_engine.py            # 人脸检测 + LBPH 训练 / 识别引擎
│   ├── urls.py                   # 应用路由
│   ├── admin.py                  # 后台注册
│   ├── templates/                # 五个页面模板
│   └── static/css/style.css      # 页面样式
└── media/                        # 上传与抓拍文件（运行时生成）
    ├── registered/               # 人员登记照片
    └── snapshots/                # 抓拍照片
```

## 页面与路由

| 页面 | 地址 | 说明 |
| --- | --- | --- |
| 登录页 | `/login/` | 用户名密码登录，未登录访问其他页自动跳转 |
| 人脸识别页 | `/recognize/` | 打开摄像头、抓拍并触发比对 |
| 比对接口 | `/api/compare/` | 接收抓拍帧，检测 + LBPH 识别 + 落库，返回 JSON |
| 识别记录页 | `/records/` | 查看历史识别结果 |
| 人员登记页 | `/register/` | 维护人脸库，上传照片并训练模型 |
| 后台管理 | `/admin/` | Django Admin 管理数据 |

## 快速开始

### 1. 克隆并安装依赖

```bash
git clone https://github.com/1Hdz/face.git
cd face
pip install -r requirements.txt
```

### 2. 数据库迁移

```bash
python manage.py migrate
```

### 3. 创建管理员账号

```bash
python manage.py createsuperuser
```

按提示输入用户名和密码，用于登录系统与后台。

### 4. 启动服务

```bash
python manage.py runserver 8000
```

浏览器访问 <http://127.0.0.1:8000/login/>，使用上一步创建的账号登录。

## 使用步骤

1. 登录后进入「人员登记」，填写姓名、工号并上传清晰正面照片，系统自动训练模型；
2. 回到「识别考勤」，点击「打开摄像头」并授权浏览器使用摄像头；
3. 正对画面后点击「抓拍并比对」，结果区显示匹配人员与相似度；
4. 识别结果自动写入「识别记录」，可随时查看。

## 识别引擎说明

核心逻辑位于 `faceapp/face_engine.py`：

1. **检测**：图像转灰度并做直方图均衡，使用 Haar 正脸级联
   （`haarcascade_frontalface_default.xml`，随 OpenCV 自带）检测人脸，
   取面积最大的一张，裁剪后对齐到 200×200。
2. **训练**：将所有已登记人员的人脸送入 LBPH 识别器训练，
   模型持久化到项目根目录 `trained_lbph.yml`。
3. **识别**：`predict` 返回人员标签与距离 `distance`（越小越相似），
   距离在阈值内判定为识别成功。

### 阈值调整

在 `face/settings.py` 中调整：

```python
LBPH_DISTANCE_THRESHOLD = 80
```

- 经常识别不到本人：适当**调大**阈值（如 90）
- 出现误识别（把别人认成库内人员）：适当**调小**阈值（如 65）

## 提高识别率的建议

- 正对摄像头，让人脸位于画面中央、占比适中
- 光线均匀，避免逆光或半边脸过暗
- 登记照片使用清晰正面照，可多登记同一人的不同照片增强稳定性
- 摄像头需在 **localhost 或 HTTPS** 环境下才能被浏览器授权调用

## 说明

- 本项目为学习 / 演示用途，LBPH 适合小规模本地考勤场景；
  如需更高精度或大规模人脸库，可替换为 InsightFace、FaceNet 等深度学习方案，
  只需重写 `face_engine.py` 中的检测与识别函数，视图层无需改动。
- `db.sqlite3`、训练模型与上传的媒体文件已在 `.gitignore` 中忽略，
  克隆后需自行迁移并登记数据。
