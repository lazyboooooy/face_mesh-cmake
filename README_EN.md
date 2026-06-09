# Face Mesh CPU — Pure CPU Face Mesh Decoupled from MediaPipe

[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/Platform-Windows%20x64-lightgrey.svg)]()
[![C++](https://img.shields.io/badge/C%2B%2B-17-blue.svg)]()

A complete face mesh desktop application **decoupled from Google MediaPipe**. Pure CPU inference with zero GPU dependency — detects faces and renders 478 facial landmarks (including iris, lips, and other fine regions) in real time via webcam or video file.

![Face Mesh Demo](face_mesh.gif)

> **Based on** Google [MediaPipe 0.10.10](https://github.com/google/mediapipe). Preserves the full face_mesh pipeline (face detection + landmark localization + mesh rendering).
>
> **中文文档**: [README.md](README.md)

---

## Features

- ✅ **Zero GPU dependency** — pure CPU inference with XNNPACK SIMD acceleration (SSE/AVX)
- ✅ **478 facial landmarks** — including iris, lips, and fine-grained regions (Attention model)
- ✅ **Real-time rendering** — stable 25–30 FPS on i7-12700H
- ✅ **Fine single-face tracking** — jump-frame optimization + previous-frame ROI reuse
- ✅ **Non-blocking pipeline** — FlowLimiterCalculator prevents frame backlog
- ✅ **Hot-reloadable configuration** — change params without recompiling
- ✅ **Video file or webcam input** — auto-detects and switches
- ✅ **Dual model support** — Attention model (478 points) and standard model (468 points)

---

## Demo

![Face Mesh Demo](face_mesh.gif)

> The GIF above shows Face Mesh running on live webcam input: 478 facial landmarks covering the entire face, including eyes, eyebrows, nose, lips, facial contour, and iris positions.

---

## Pipeline Architecture

```
Camera Frame (OpenCV)
  → FlowLimiterCalculator (rate limiting, prevents backlog)
  → FaceLandmarkFrontCpu (face detection + landmark tracking)
      ├── FaceDetectionShortRange (128×128 SSD face detection)
      ├── FaceLandmarkCpu (192×192 landmark detection, 478 points with iris)
      │   └── XNNPACK Delegate (CPU-accelerated inference)
      └── PreviousLoopbackCalculator (previous-frame ROI reuse, jump-frame optimization)
  → FaceRendererCpu (landmark + detection box overlay)
  → Output Frame (OpenCV imshow)
```

**Core design decision**: Uses `FlowLimiterCalculator` to ensure at most one frame is in-flight within the pipeline. Combined with `PreviousLoopbackCalculator` for jump-frame optimization — once a face is detected, the next frame reuses the previous detection's ROI for tracking, skipping redundant face detection and significantly reducing computation.

---

## 12 Calculator Subgraphs

| Subgraph (.pbtxt) | Function |
|-------------------|----------|
| `face_mesh_desktop_live` | Top-level entry: rate-limit → detect → render |
| `face_landmark_front_cpu` | Face tracking scheduler, jump-frame optimization, detection-landmark association |
| `face_detection_short_range_cpu` | CPU short-range face detection wrapper |
| `face_detection_short_range` | Detection parameter config (128×128, 896 anchors) |
| `face_detection` | Generic detection flow (tensor conversion → inference → NMS → projection) |
| `face_detection_front_detection_to_roi` | Detection box → eye-aligned rotated ROI |
| `face_landmark_cpu` | Landmark detection (confidence threshold, coordinate projection) |
| `face_landmarks_model_loader` | Load model based on `with_attention` flag |
| `tensors_to_face_landmarks` | 468 landmark decoding (no iris refinement) |
| `tensors_to_face_landmarks_with_attention` | 478 refined landmark decoding (lips/eyes/iris) |
| `face_landmark_landmarks_to_roi` | Landmarks → ROI (for next-frame tracking) |
| `face_renderer_cpu` | Detection box + landmarks + ROI visualization overlay |

---

## Models

| Model | Size | Purpose |
|-------|------|---------|
| `face_detection_short_range.tflite` | 225 KB | Face detection (128×128 SSD, 896 anchors) |
| `face_landmark_with_attention.tflite` | 2.4 MB | Facial landmarks 478 points (iris + lip refinement) |
| `face_landmark.tflite` | 1.2 MB | Facial landmarks 468 points (no iris, fallback) |

### Detection Model Details

| Parameter | Value |
|-----------|-------|
| Architecture | SSD (Single Shot MultiBox Detector) |
| Input size | 128×128 RGB |
| Anchors | 896 (4 feature layers, strides [8, 16, 16, 16]) |
| Outputs | Bounding box + 6 keypoints per detection |
| NMS | Weighted NMS, IoU threshold 0.3 |

### Landmark Model Details

| Parameter | Value |
|-----------|-------|
| Architecture | Attention-based Mesh Regression (MobileNetV2 backbone) |
| Input size | 192×192 RGB (ROI rotation-aligned) |
| Output (standard) | 468 3D landmarks |
| Output (attention) | 478 3D landmarks (lip contour + iris + eye contour refinement) |
| Quantization | FP32 (full precision) |

---

## Quick Start

### Prerequisites

- **Windows 10/11 x64**
- **Visual Studio 2022** with C++ CMake tools
- **CMake** 3.16+

### Build

```bash
cd face_mesh
cmake -B build -S .
cmake --build build --config Release
```

Output: `build/Release/face_mesh_cpu.exe`

### Run

```bash
cd build/Release
./face_mesh_cpu.exe
```

Uses camera 0 by default. Press `ESC` in the OpenCV window to exit.

### Configuration

Edit `face_mesh_config.ini` (auto-copied next to the exe at build time):

```ini
[paths]
resource_root_dir = resource    # Root for model and graph files
graph_config = graphs/face_mesh_desktop_live.pbtxt

[video]
input =                         # Video file path (leave empty for webcam)
output =                        # Output MP4 (reserved, not yet implemented)

[models]
face_detection = mediapipe/modules/face_detection/face_detection_short_range.tflite
face_landmark = mediapipe/modules/face_landmark/face_landmark.tflite
face_landmark_with_attention = mediapipe/modules/face_landmark/face_landmark_with_attention.tflite

[execution]
num_threads = 2                 # TFLite inference threads (0 = auto)
xnnpack_enable = true           # XNNPACK SIMD acceleration
```

Command-line overrides (take precedence over INI):

```bash
./face_mesh_cpu.exe --input_video_path=D:/video.mp4 --config_file=D:/custom.ini
```

---

## Directory Structure

```
face_mesh/
├── CMakeLists.txt                       # Build config (C++17, MSVC)
├── README.md（中文）
├── README_EN.md（English）
├── LICENSE
├── face_mesh.gif                        # Project demo GIF
├── src/
│   ├── main.cc                          # Entry: graph loading, camera capture, OpenCV display
│   ├── glog_config.h                    # GLog pre-include for MSVC
│   └── mediapipe/                       # MediaPipe framework + calculators
│       ├── abseil_log/                  # Abseil log stubs
│       ├── calculators/                 # Core / image / tensor / TFLite / util calculators
│       ├── framework/                   # Graph engine, packets, formats, tools
│       ├── generated_subgraphs/         # Pbtxt → C++ embedded subgraphs (12 total)
│       ├── gpu/                         # GPU buffer management (Image type only, no OpenGL)
│       ├── graphs/face_mesh/            # Face mesh renderer calculator
│       ├── tflite_kernels/              # Custom TFLite op kernels
│       └── util/tflite/                 # OpResolver, custom op registration
├── resource/
│   ├── face_mesh_config.ini             # Runtime configuration
│   ├── graphs/                          # MediaPipe calculator subgraphs (.pbtxt, 12 total)
│   └── mediapipe/modules/
│       ├── face_detection/
│       │   └── face_detection_short_range.tflite  # Detection model (225 KB)
│       └── face_landmark/
│           ├── face_landmark.tflite              # Landmark model (1.2 MB)
│           └── face_landmark_with_attention.tflite  # Landmark model (2.4 MB)
├── 3rdparty/                            # Pre-built third-party dependencies
│   ├── tflite/        (94 MB)           #   opencv/          (62 MB)
│   ├── protobuf/      (36 MB)           #   abseil/          (18 MB)
│   ├── XNNPACK/       (3.7 MB)          #   eigen/           (header-only)
│   └── ... (ruy, cpuinfo, pthreadpool, flatbuffers, farmhash, etc.)
└── cmake/
    ├── protoc.exe                       # Protocol Buffer compiler
    └── regenerate_subgraphs.py          # Pbtxt → C++ subgraph code generator
```

---

## Custom TFLite Operators

The project registers 6 MediaPipe custom TFLite ops:

| Operator | Purpose |
|----------|---------|
| `MaxPoolingWithArgmax2D` | Max pooling with position recording |
| `MaxUnpooling2D` | Max unpooling |
| `Convolution2DTransposeBias` | Transposed convolution with bias |
| `TransformTensorBilinear` | Bilinear tensor transformation |
| `TransformLandmarks` | Landmark coordinate transformation |
| `Landmarks2TransformMatrix` | Landmarks → transformation matrix |

Only 39 built-in ops are registered (out of 140+ in TFLite), including: `Add`, `Conv2D`, `DepthwiseConv2D`, `ReLU`, `Sigmoid`, `Reshape`, `ResizeBilinear`, `Concatenation`, etc. Selective op registration reduces linker output size.

---

## Technical Highlights

- **Jump-frame optimization**: Once a face is detected, the ROI is directly inferred from landmarks for the next frame, skipping face detection to reduce computation
- **ROI rotation alignment**: Face rectangle is rotated to horizontal based on the eye line, improving landmark detection accuracy
- **Single-frame rate limiting**: `FlowLimiterCalculator` ensures at most one frame is in-flight, preventing backlog
- **Selective op registration**: Only 39 built-in ops registered (down from 140+), reducing linker output
- **Zero GPU dependency**: Pure CPU inference (XNNPACK + SSE/AVX), no OpenGL/CUDA
- **Dual model architecture**: Automatically loads Attention (478 points) or standard (468 points) model based on `with_attention` config

---

## Changes from Original MediaPipe

This project is derived from [MediaPipe](https://github.com/google/mediapipe) 0.10.10 by Google. Original paper: [MediaPipe: A Framework for Building Perception Pipelines](https://arxiv.org/abs/1906.08172).

Differences from the original face_mesh:

- ❌ Removed GPU/OpenGL dependencies (pure CPU inference)
- ❌ Removed Bazel build system (switched to CMake)
- ❌ Removed Android/iOS/Linux platform code (Windows only)
- ✅ Preserved full face detection + landmark pipeline (12 subgraphs)
- ✅ Preserved dual model support (Attention + standard)
- ✅ Added hot-reloadable INI configuration
- ✅ Added camera buffer draining (prevents backlog)
- ✅ Added command-line argument overrides

---

## Performance (i7-12700H)

| Metric | Value |
|--------|-------|
| Face detection | 3–8 ms |
| Landmark inference | 8–15 ms |
| Total frame processing | 12–25 ms |
| Real-time FPS | 25–30 |
| RAM usage | ~150 MB |
| EXE size | 6.8 MB |
| Total model size | 3.8 MB |

---

## Comparison with Other Approaches

| Solution | Landmarks | Inference | Model Size | CPU FPS |
|----------|-----------|-----------|------------|---------|
| **This project** | 478 / 468 | CPU (XNNPACK) | 3.8 MB | 25–30 |
| [face_detection](https://github.com/google/mediapipe) | 6 | CPU (XNNPACK) | 225 KB | 25–30 |
| MediaPipe face_mesh (original) | 478 | CPU/GPU | 2.6 MB | 20–30 |
| OpenCV Facemark | 68 | CPU | ~1 MB | 60+ |
| dlib | 68 | CPU | ~100 MB | 10–15 |
| Google ML Kit | 478 | Mobile GPU | — | 30 |

> [face_detection](https://github.com/google/mediapipe) is a lightweight stripped-down version of this project, keeping only the face detection portion (6 keypoints) with a model size of just 225 KB. If you don't need the full 478 facial landmarks, consider using the lighter face_detection instead.

---

## Limitations

- **Single face only**: `num_faces = 1`, pipeline optimized for single-face tracking (multi-face is configurable but FPS drops significantly)
- **Short-range detection**: 128×128 detection input — weak on distant or small faces (< 20 px)
- **Profile-face robustness**: Landmark accuracy degrades significantly for faces rotated beyond 60°, an inherent limitation of monocular approaches
- **Windows only**: Currently MSVC-only. Uses `GetModuleFileNameA` and DirectShow (`CAP_DSHOW`)
- **No video output**: MP4 export is reserved in the config schema but not yet implemented
- **Large 3rdparty footprint**: ~238 MB of pre-built libraries. Selective source compilation could reduce this to ~50 MB

---

## License

This project is open-sourced under the **Apache License 2.0**. See [LICENSE](LICENSE) for the full text.

The original MediaPipe project is Copyright Google LLC, also under Apache 2.0.

---

## Acknowledgements

- [Google MediaPipe](https://developers.google.com/mediapipe) — original framework and models
- [TensorFlow Lite](https://www.tensorflow.org/lite) — inference engine
- [XNNPACK](https://github.com/google/XNNPACK) — CPU SIMD acceleration
- [OpenCV](https://opencv.org/) — camera I/O and rendering
- [SSD: Single Shot MultiBox Detector](https://arxiv.org/abs/1512.02325) — Liu et al., ECCV 2016
- [Attention Mesh](https://arxiv.org/abs/2006.10962) — Google Research, 2020 (478-point face mesh model)
