# Face Mesh CPU — 从 MediaPipe 解耦的纯 CPU 人脸网格

[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/Platform-Windows%20x64-lightgrey.svg)]()
[![C++](https://img.shields.io/badge/C%2B%2B-17-blue.svg)]()

一个从 **Google MediaPipe** 中解耦出的完整人脸网格桌面端应用。纯 CPU 推理，零 GPU 依赖，通过摄像头或视频文件实时检测人脸并渲染 478 个面部关键点（含虹膜、嘴唇等精细区域）。

![Face Mesh 运行效果](face_mesh.gif)

> **基于** Google [MediaPipe 0.10.10](https://github.com/google/mediapipe)，保留完整的 face_mesh 管线（人脸检测 + 关键点定位 + 网格渲染）。
>
> **English Documentation**: [README_EN.md](README_EN.md)

---

## 特性

- ✅ **零 GPU 依赖** — 纯 CPU 推理，XNNPACK SIMD 加速（SSE/AVX）
- ✅ **478 个面部关键点** — 含虹膜、嘴唇等精细区域（Attention 模型）
- ✅ **实时渲染** — i7-12700H 上稳定 25~30 FPS
- ✅ **单人脸精细跟踪** — 跳帧优化 + 上一帧 ROI 复用
- ✅ **管线不阻塞** — FlowLimiterCalculator 限流，确保帧不积压
- ✅ **运行时热配置** — 改参数无需重新编译
- ✅ **视频文件或摄像头输入** — 自动识别切换
- ✅ **双模型可选** — Attention 模型（478 点）与标准模型（468 点）按需切换

---

## 运行效果

![Face Mesh 运行效果](face_mesh.gif)

> 上图展示了 Face Mesh 在摄像头输入下的实时运行效果：478 个面部关键点覆盖全脸，包括眼睛、眉毛、鼻子、嘴唇、面部轮廓以及虹膜位置。

---

## 管线架构

```
摄像头帧 (OpenCV)
  → FlowLimiterCalculator（限流，防止积压）
  → FaceLandmarkFrontCpu（人脸检测 + 关键点跟踪）
      ├── FaceDetectionShortRange（128×128 SSD 人脸检测）
      ├── FaceLandmarkCpu（192×192 关键点检测，478 点含虹膜）
      │   └── XNNPACK Delegate（CPU 加速推理）
      └── PreviousLoopbackCalculator（上一帧 ROI 复用，跳帧优化）
  → FaceRendererCpu（关键点 + 检测框渲染到图像）
  → 输出帧 (OpenCV imshow)
```

**核心设计决策**：使用 `FlowLimiterCalculator` 确保管线内同时只有 1 帧在飞，配合 `PreviousLoopbackCalculator` 实现跳帧优化——上一帧检测到人脸后，直接用关键点推算出 ROI 供下一帧跟踪，跳过重复的人脸检测，大幅降低计算开销。

---

## 12 个计算子图

| 子图 (.pbtxt) | 功能 |
|---------------|------|
| `face_mesh_desktop_live` | 顶层入口：限流→检测→渲染 |
| `face_landmark_front_cpu` | 人脸跟踪调度、跳帧优化、检测-关键点关联 |
| `face_detection_short_range_cpu` | CPU 短距离人脸检测包装器 |
| `face_detection_short_range` | 检测参数配置（128×128, 896 锚框） |
| `face_detection` | 通用检测流程（张量转换→推理→NMS→投影） |
| `face_detection_front_detection_to_roi` | 检测框→眼对齐旋转 ROI |
| `face_landmark_cpu` | 关键点检测（置信度阈值、坐标投影） |
| `face_landmarks_model_loader` | 根据 `with_attention` 标志加载模型 |
| `tensors_to_face_landmarks` | 468 关键点解码（无虹膜增强） |
| `tensors_to_face_landmarks_with_attention` | 478 关键点精炼解码（唇/眼/虹膜） |
| `face_landmark_landmarks_to_roi` | 关键点→ROI（供下一帧跟踪） |
| `face_renderer_cpu` | 检测框 + 关键点 + ROI 可视化渲染 |

---

## 模型

| 模型 | 大小 | 用途 |
|------|------|------|
| `face_detection_short_range.tflite` | 225 KB | 人脸检测（128×128 SSD，896 锚框） |
| `face_landmark_with_attention.tflite` | 2.4 MB | 面部关键点 478 点（含虹膜、唇部增强） |
| `face_landmark.tflite` | 1.2 MB | 面部关键点 468 点（无虹膜，备选） |

### 检测模型详情

| 参数 | 值 |
|------|-----|
| 架构 | SSD（Single Shot MultiBox Detector） |
| 输入尺寸 | 128×128 RGB |
| 锚框数量 | 896（4 层特征图，步长 [8, 16, 16, 16]） |
| 输出 | 检测框 + 6 个关键点（眼/鼻/嘴/耳） |
| NMS | Weighted NMS，IoU 阈值 0.3 |

### 关键点模型详情

| 参数 | 值 |
|------|-----|
| 架构 | Attention-based Mesh 回归（MobileNetV2 骨干） |
| 输入尺寸 | 192×192 RGB（ROI 旋转对齐） |
| 输出（标准） | 468 个 3D 关键点 |
| 输出（Attention） | 478 个 3D 关键点（唇轮廓 + 虹膜 + 眼轮廓增强） |
| 量化 | FP32（全精度） |

---

## 快速开始

### 环境要求

- **Windows 10/11 x64**
- **Visual Studio 2022**（含 C++ CMake 工具）
- **CMake** 3.16+

### 构建

```bash
cd face_mesh
cmake -B build -S .
cmake --build build --config Release
```

产物位于 `build/Release/face_mesh_cpu.exe`。

### 运行

```bash
cd build/Release
./face_mesh_cpu.exe
```

默认使用摄像头 0，在 OpenCV 窗口中按 `ESC` 退出。

### 配置

编辑 `face_mesh_config.ini`（构建时自动复制到 exe 同目录）：

```ini
[paths]
resource_root_dir = resource    # 模型和图文件根目录
graph_config = graphs/face_mesh_desktop_live.pbtxt

[video]
input =                         # 视频文件路径（留空则用摄像头）
output =                        # 输出 MP4（预留，暂未实现）

[models]
face_detection = mediapipe/modules/face_detection/face_detection_short_range.tflite
face_landmark = mediapipe/modules/face_landmark/face_landmark.tflite
face_landmark_with_attention = mediapipe/modules/face_landmark/face_landmark_with_attention.tflite

[execution]
num_threads = 2                 # TFLite 推理线程数（0 = 自动）
xnnpack_enable = true           # XNNPACK SIMD 加速
```

命令行参数覆盖（优先级高于 INI）：

```bash
./face_mesh_cpu.exe --input_video_path=D:/video.mp4 --config_file=D:/custom.ini
```

---

## 目录结构

```
face_mesh/
├── CMakeLists.txt                       # 构建配置（C++17, MSVC）
├── README.md（中文）
├── README_EN.md（English）
├── LICENSE
├── face_mesh.gif                        # 项目运行效果图
├── src/
│   ├── main.cc                          # 入口：加载图、摄像头捕获、OpenCV 显示
│   ├── glog_config.h                    # GLog 预包含头文件（MSVC）
│   └── mediapipe/                       # MediaPipe 框架 + 计算器
│       ├── abseil_log/                  # Abseil 日志桩
│       ├── calculators/                 # 核心/图像/张量/TFLite/工具 计算器
│       ├── framework/                   # 图执行引擎、包管理、格式定义
│       ├── generated_subgraphs/         # Pbtxt → C++ 嵌入子图（12 个）
│       ├── gpu/                         # GPU 缓冲管理（仅 Image 类型，无 OpenGL）
│       ├── graphs/face_mesh/            # 面网渲染计算器
│       ├── tflite_kernels/              # 自定义 TFLite 算子内核
│       └── util/tflite/                 # OpResolver、自定义算子注册
├── resource/
│   ├── face_mesh_config.ini             # 运行时配置文件
│   ├── graphs/                          # MediaPipe 计算子图（.pbtxt，12 个）
│   └── mediapipe/modules/
│       ├── face_detection/
│       │   └── face_detection_short_range.tflite  # 检测模型（225 KB）
│       └── face_landmark/
│           ├── face_landmark.tflite              # 关键点模型（1.2 MB）
│           └── face_landmark_with_attention.tflite  # 关键点模型（2.4 MB）
├── 3rdparty/                            # 预编译第三方依赖
│   ├── tflite/        (94 MB)           #   opencv/          (62 MB)
│   ├── protobuf/      (36 MB)           #   abseil/          (18 MB)
│   ├── XNNPACK/       (3.7 MB)          #   eigen/           (仅头文件)
│   └── ...（ruy, cpuinfo, pthreadpool, flatbuffers, farmhash 等）
└── cmake/
    ├── protoc.exe                       # Protocol Buffer 编译器
    └── regenerate_subgraphs.py          # Pbtxt → C++ 子图代码生成
```

---

## 自定义 TFLite 算子

项目注册了 6 个 MediaPipe 自定义 TFLite 算子：

| 算子 | 用途 |
|------|------|
| `MaxPoolingWithArgmax2D` | 最大池化 + 位置记录 |
| `MaxUnpooling2D` | 最大反池化 |
| `Convolution2DTransposeBias` | 转置卷积 + 偏置 |
| `TransformTensorBilinear` | 双线性张量变换 |
| `TransformLandmarks` | 关键点坐标变换 |
| `Landmarks2TransformMatrix` | 关键点→变换矩阵 |

内置算子仅注册 face mesh 需要的 39 个（TFLite 共有 140+），包括：`Add`、`Conv2D`、`DepthwiseConv2D`、`ReLU`、`Sigmoid`、`Reshape`、`ResizeBilinear`、`Concatenation` 等。选择性算子注册可有效减小链接产物体积。

---

## 技术要点

- **跳帧优化**：上一帧检测到人脸后，直接用关键点推算出 ROI，跳过本帧人脸检测，大幅降低计算量
- **ROI 旋转对齐**：基于双眼连线将人脸矩形旋转至水平，提高关键点检测精度
- **单帧限流**：`FlowLimiterCalculator` 确保管线内同时只有 1 帧在飞，防止帧积压
- **选择性算子注册**：只注册 39 个内置算子（原 140+），减少链接产物
- **无 GPU 依赖**：纯 CPU 推理（XNNPACK + SSE/AVX），无 OpenGL/CUDA
- **双模型架构**：根据 `with_attention` 配置自动加载 Attention（478 点）或标准（468 点）模型

---

## 与原项目的差异

本项目基于 [MediaPipe](https://github.com/google/mediapipe) 0.10.10（Google 开源多媒体机器学习管线框架）解耦，原论文：[MediaPipe: A Framework for Building Perception Pipelines](https://arxiv.org/abs/1906.08172)。

相比原 face_mesh 的改动：

- ❌ 移除 GPU/OpenGL 依赖（纯 CPU 推理）
- ❌ 移除 Bazel 构建系统（改用 CMake）
- ❌ 移除 Android/iOS/Linux 平台代码（仅保留 Windows）
- ✅ 保留完整的人脸检测 + 关键点管线（12 个子图）
- ✅ 保留双模型支持（Attention + 标准）
- ✅ 新增 INI 热配置
- ✅ 新增摄像头实时缓冲清空（防积压）
- ✅ 新增命令行参数覆盖

---

## 性能数据（i7-12700H）

| 指标 | 数值 |
|------|------|
| 人脸检测耗时 | 3~8 ms |
| 关键点推理耗时 | 8~15 ms |
| 单帧总处理耗时 | 12~25 ms |
| 实时帧率 | 25~30 FPS |
| 内存占用 | ~150 MB |
| 可执行文件大小 | 6.8 MB |
| 模型总大小 | 3.8 MB |

---

## 与其他方案对比

| 方案 | 关键点数 | 推理方式 | 模型大小 | CPU FPS |
|------|----------|----------|----------|---------|
| **本项目** | 478 / 468 | CPU (XNNPACK) | 3.8 MB | 25~30 |
| [face_detection](https://github.com/google/mediapipe) | 6 | CPU (XNNPACK) | 225 KB | 25~30 |
| MediaPipe face_mesh (原版) | 478 | CPU/GPU | 2.6 MB | 20~30 |
| OpenCV Facemark | 68 | CPU | ~1 MB | 60+ |
| dlib | 68 | CPU | ~100 MB | 10~15 |
| Google ML Kit | 478 | 移动端 GPU | — | 30 |

> [face_detection](https://github.com/google/mediapipe) 是本项目的轻量精简版，仅保留人脸检测部分（6 个关键点），模型仅 225 KB。如不需要完整的 478 个面部关键点，可选用更轻量的 face_detection。

---

## 局限性

- **仅支持单人脸**：`num_faces = 1`，管线为单人脸跟踪优化（多人脸可调但 FPS 下降明显）
- **短距离检测**：128×128 检测输入，远距离/小尺寸人脸（< 20px）检测能力弱
- **侧脸鲁棒性**：大角度侧脸（> 60°）关键点精度下降，这是单目方案的固有局限
- **仅支持 Windows**：当前仅支持 MSVC 编译，使用了 `GetModuleFileNameA` 和 DirectShow（`CAP_DSHOW`）
- **无视频输出**：MP4 写入已在配置中预留参数，但尚未实现
- **第三方库体积大**：预编译依赖约 238 MB，通过源码选择性编译可压缩至约 50 MB

---

## 许可证

本项目基于 **Apache License 2.0** 开源，详见 [LICENSE](LICENSE)。

原始 MediaPipe 项目版权归 Google LLC 所有，同样采用 Apache 2.0 协议。

---

## 致谢

- [Google MediaPipe](https://developers.google.com/mediapipe) — 原始框架与模型
- [TensorFlow Lite](https://www.tensorflow.org/lite) — 推理引擎
- [XNNPACK](https://github.com/google/XNNPACK) — CPU SIMD 加速
- [OpenCV](https://opencv.org/) — 摄像头 I/O 与渲染
- [SSD: Single Shot MultiBox Detector](https://arxiv.org/abs/1512.02325) — Liu et al., ECCV 2016
- [Attention Mesh](https://arxiv.org/abs/2006.10962) — Google Research, 2020（478 点人脸网格模型）
