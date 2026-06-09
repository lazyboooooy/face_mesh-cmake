#include "mediapipe/framework/calculator_framework.h"
#include "mediapipe/framework/subgraph.h"
#include "mediapipe/framework/port/parse_text_proto.h"
namespace mediapipe {
static const char* kCfg = R"pb(
# MediaPipe graph to detect faces. (CPU input and inference.)

# The input image, either ImageFrame, or (multi-backend) Image.
input_stream: "IMAGE:image"

# Detected faces. (std::vector<Detection>)
output_stream: "DETECTIONS:detections"

node {
  calculator: "FaceDetectionShortRange"
  input_stream: "IMAGE:image"
  output_stream: "DETECTIONS:detections"
  node_options: {
    [type.googleapis.com/mediapipe.FaceDetectionOptions] {
      delegate { xnnpack {} }
    }
  }
}
)pb";
class FaceDetectionShortRangeCpu : public Subgraph {
 public:
  absl::StatusOr<CalculatorGraphConfig> GetConfig(const SubgraphOptions&) override {
    CalculatorGraphConfig config;
    if (!ParseTextProto(kCfg, &config)) return absl::InternalError("Bad subgraph: FaceDetectionShortRangeCpu");
    return config;
  }
};
REGISTER_MEDIAPIPE_GRAPH(FaceDetectionShortRangeCpu);
}  // namespace mediapipe
