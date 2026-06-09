#!/usr/bin/env python3
"""
Regenerate subgraph .cc files from .pbtxt files.

Strategy: strip type, graph_options, and option_value lines, then
add model_path directly to node_options for nodes that need it.
"""
import os, re, sys
from collections import defaultdict

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(SCRIPT_DIR)
GRAPHS_DIR = os.path.join(PROJECT_DIR, "resource", "graphs")
OUTPUT_DIR = os.path.join(PROJECT_DIR, "src", "mediapipe", "generated_subgraphs")

# CPU-only subgraph priority — 11 subgraphs in dependency chain
FILENAME_PRIORITY = [
    "face_detection_short_range_cpu.pbtxt",
    "face_detection.pbtxt",
    "face_detection_short_range.pbtxt",
    "face_detection_front_detection_to_roi.pbtxt",
    "face_landmark_front_cpu.pbtxt",
    "face_landmark_cpu.pbtxt",
    "face_landmark_landmarks_to_roi.pbtxt",
    "face_landmarks_model_loader.pbtxt",
    "face_renderer_cpu.pbtxt",
    "tensors_to_face_landmarks.pbtxt",
    "tensors_to_face_landmarks_with_attention.pbtxt",
]

def get_priority(filename):
    base = os.path.basename(filename)
    if base in FILENAME_PRIORITY:
        return FILENAME_PRIORITY.index(base)
    return 50  # default

def extract_type_name(text):
    m = re.search(r'type:\s*"([^"]+)"', text)
    return m.group(1) if m else None

def strip_type_line(text):
    return re.sub(r'^type:\s*"[^"]*"\s*\n', '', text, flags=re.MULTILINE)

def strip_graph_options(text):
    KEYWORD = "graph_options:"
    result = []
    i = 0
    n = len(text)
    while i < n:
        if text[i:i+len(KEYWORD)] == KEYWORD:
            line_start = text.rfind('\n', 0, i) + 1
            prefix = text[line_start:i]
            if prefix.strip() == "":
                j = i + len(KEYWORD)
                while j < n and text[j] in ' \t\r\n':
                    j += 1
                if j < n and text[j] == '{':
                    brace_count = 1
                    j += 1
                    while j < n and brace_count > 0:
                        if text[j] == '{':
                            brace_count += 1
                        elif text[j] == '}':
                            brace_count -= 1
                        j += 1
                    if j < n and text[j] == '\n':
                        j += 1
                    while j < n and text[j:j+1] == '\n':
                        j += 1
                    i = j
                    continue
        result.append(text[i])
        i += 1
    return ''.join(result)

def strip_option_values(text):
    return re.sub(r'^\s*option_value:\s*"[^"]*"\s*\n', '', text, flags=re.MULTILINE)

def inject_into_options_block(text, ext_name, fields):
    """
    Inject field values into a protobuf extension options block.
    Uses brace counting to handle nested braces in options content.
    ext_name: e.g. "mediapipe.SsdAnchorsCalculatorOptions.ext"
    fields: list of (indent, value_str) tuples to inject before closing brace
    """
    pattern = f'[{ext_name}]'
    result = []
    i = 0
    n = len(text)

    while i < n:
        # Find the pattern
        pos = text.find(pattern, i)
        if pos < 0:
            result.append(text[i:])
            break

        # Copy everything up to and including the pattern
        result.append(text[i:pos + len(pattern)])

        # Now find the opening brace after the pattern (skip whitespace)
        j = pos + len(pattern)
        while j < n and text[j] in ' \t\r\n':
            result.append(text[j])
            j += 1

        if j < n and text[j] == '{':
            # Count braces to find matching closing brace
            brace_start = j
            brace_count = 1
            j += 1
            while j < n and brace_count > 0:
                if text[j] == '{':
                    brace_count += 1
                elif text[j] == '}':
                    brace_count -= 1
                    if brace_count == 0:
                        break
                j += 1

            # Now j points to the matching closing brace
            # Extract the content between braces
            inner_content = text[brace_start+1:j]

            # Check which fields to inject and which to replace
            existing_lines = inner_content.split('\n')
            inject_fields = {v.split(':')[0].strip(): (indent, v) for indent, v in fields}

            new_lines = []
            injected = set()
            for line in existing_lines:
                stripped = line.strip()
                if ':' in stripped:
                    field_name = stripped.split(':')[0].strip()
                    if field_name in inject_fields:
                        # Replace this line with injected value
                        indent_str = line[:len(line) - len(line.lstrip())]
                        new_lines.append(f'{indent_str}{inject_fields[field_name][1]}')
                        injected.add(field_name)
                        continue
                new_lines.append(line)

            # Add remaining fields that weren't in existing content
            for indent, value_str in fields:
                field_name = value_str.split(':')[0].strip()
                if field_name not in injected:
                    new_lines.append(f'{indent}{value_str}')

            result.append('{')
            result.append('\n'.join(new_lines))
            result.append('\n        }')
            i = j + 1
        else:
            result.append(text[j:j+1] if j < n else '')
            i = j + 1

    return ''.join(result)

def inject_face_detection_config(text):
    """Inject short_range config values into FaceDetection subgraph nodes."""

    # InferenceCalculator: inject model_path
    text = inject_into_options_block(
        text, "mediapipe.InferenceCalculatorOptions.ext",
        [("          ", 'model_path: "mediapipe/modules/face_detection/face_detection_short_range.tflite"')]
    )

    # ImageToTensorCalculator: inject output_tensor_width, output_tensor_height
    text = inject_into_options_block(
        text, "mediapipe.ImageToTensorCalculatorOptions.ext",
        [("          ", "output_tensor_width: 128"),
         ("          ", "output_tensor_height: 128")]
    )

    # SsdAnchorsCalculator: inject strides, num_layers, input_size (override hard-coded num_layers:1)
    text = inject_into_options_block(
        text, "mediapipe.SsdAnchorsCalculatorOptions.ext",
        [("          ", "num_layers: 4"),  # override hard-coded 1
         ("          ", "input_size_width: 128"),
         ("          ", "input_size_height: 128"),
         ("          ", "strides: 8"),
         ("          ", "strides: 16"),
         ("          ", "strides: 16"),
         ("          ", "strides: 16"),
         ("          ", "interpolated_scale_aspect_ratio: 1.0")]
    )

    # TensorsToDetectionsCalculator: inject scale/box/min_score values
    text = inject_into_options_block(
        text, "mediapipe.TensorsToDetectionsCalculatorOptions.ext",
        [("          ", "num_boxes: 896"),
         ("          ", "x_scale: 128.0"),
         ("          ", "y_scale: 128.0"),
         ("          ", "h_scale: 128.0"),
         ("          ", "w_scale: 128.0"),
         ("          ", "min_score_thresh: 0.5")]
    )

    return text

def extract_graph_options_types(text):
    """Extract Any type URLs from graph_options blocks for later programmatic restoration."""
    types = []
    for m in re.finditer(r'graph_options:\s*\{\s*\[([^\]]+)\]', text):
        types.append(m.group(1))
    return types

def clean_pbtxt_text(text, filename=""):
    text = strip_type_line(text)
    text = strip_graph_options(text)
    text = strip_option_values(text)

    # For the FaceDetection modular subgraph, inject config values
    # that were previously provided via option_value chain
    base = os.path.basename(filename) if os.path.sep in filename else filename
    if base == "face_detection.pbtxt":
        text = inject_face_detection_config(text)
        print(f"    Injected face detection config into {base}")

    return text.strip() + '\n'

# Map protobuf type URLs to C++ types
TYPE_URL_TO_CPP = {
    "type.googleapis.com/mediapipe.FaceDetectionOptions": {
        "cpp_type": "mediapipe::FaceDetectionOptions",
        "header": "mediapipe/modules/face_detection/face_detection.pb.h",
    },
    "type.googleapis.com/mediapipe.FaceLandmarkOptions": {
        "cpp_type": "mediapipe::FaceLandmarkOptions",
        "header": "mediapipe/modules/face_landmark/face_landmark.pb.h",
    },
}

def generate_subgraph_cc(type_name, cleaned_text, graph_opt_types=None):
    """Generate C++ subgraph registration with ParseTextProto."""
    return f'''#include "mediapipe/framework/calculator_framework.h"
#include "mediapipe/framework/subgraph.h"
#include "mediapipe/framework/port/parse_text_proto.h"
namespace mediapipe {{
static const char* kCfg = R"pb(
{cleaned_text})pb";
class {type_name} : public Subgraph {{
 public:
  absl::StatusOr<CalculatorGraphConfig> GetConfig(const SubgraphOptions&) override {{
    CalculatorGraphConfig config;
    if (!ParseTextProto(kCfg, &config)) return absl::InternalError("Bad subgraph: {type_name}");
    return config;
  }}
}};
REGISTER_MEDIAPIPE_GRAPH({type_name});
}}  // namespace mediapipe
'''

def main():
    graphs_dir = os.path.normpath(GRAPHS_DIR)
    output_dir = os.path.normpath(OUTPUT_DIR)

    pbtxt_files = []
    for f in os.listdir(graphs_dir):
        if f.endswith('.pbtxt') and f != 'face_mesh_desktop_live.pbtxt':
            pbtxt_files.append(os.path.join(graphs_dir, f))

    pbtxt_data = {}
    for f in pbtxt_files:
        with open(f, 'r', encoding='utf-8') as fp:
            text = fp.read()
        type_name = extract_type_name(text)
        if type_name:
            pbtxt_data[f] = {
                'type_name': type_name,
                'text': text,
                'graph_opt_types': extract_graph_options_types(text),
                'priority': get_priority(f)
            }

    by_type = defaultdict(list)
    for fpath, data in pbtxt_data.items():
        by_type[data['type_name']].append((fpath, data))

    selected = {}
    for type_name, entries in by_type.items():
        entries.sort(key=lambda x: x[1]['priority'])
        best = entries[0]
        selected[type_name] = best
        if len(entries) > 1:
            print(f"  Type '{type_name}' has {len(entries)} variants, selected: {os.path.basename(best[0])}")
            for fpath, data in entries[1:]:
                print(f"    - skipped: {os.path.basename(fpath)} (priority {data['priority']})")

    os.makedirs(output_dir, exist_ok=True)
    generated = 0
    for type_name, (fpath, data) in sorted(selected.items()):
        cleaned = clean_pbtxt_text(data['text'], fpath)
        cc_content = generate_subgraph_cc(type_name, cleaned, data['graph_opt_types'])

        out_file = os.path.join(output_dir, f"{type_name}_subgraph.cc")
        with open(out_file, 'w', encoding='utf-8') as fp:
            fp.write(cc_content)
        generated += 1
        tag = " (has graph_options)" if data['graph_opt_types'] else ""
        print(f"  Generated: {type_name}_subgraph.cc <- {os.path.basename(fpath)}{tag}")

    print(f"\nGenerated {generated} subgraph .cc files.")

if __name__ == '__main__':
    main()
