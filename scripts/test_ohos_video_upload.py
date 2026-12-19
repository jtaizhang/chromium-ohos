#!/usr/bin/env python3
"""Compile the pinned output selector with controlled GPU capability combinations."""
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "media/mojo/clients/mojo_gpu_video_accelerator_factories.cc"

# Keep the production format selection (including its build guards) intact.
# Mock only the context and GPU capability inputs. This is a host smoke test,
# not a substitute for a video playback test on a device.
FIXTURE = r"""
#include <cstddef>
#include <initializer_list>
#include <cstdio>
#define BUILDFLAG(flag) flag
#define DCHECK(c) ((void)0)
namespace media {
using VideoPixelFormat = unsigned;
size_t BitDepth(VideoPixelFormat f) { return f; }
struct GpuVideoAcceleratorFactories {
  enum class OutputFormat { UNDEFINED, NV12, P010, YV12, XR30, XB30 };
};
}
using Fmt = media::GpuVideoAcceleratorFactories::OutputFormat;
struct Context {
  bool supports_ycbcr_nv12_sampling = false;
  bool supports_ycbcr_p010_sampling = false;
  bool texture_rg = false;
  bool image_ar30 = false;
  bool image_ab30 = false;
  bool lost = false;
  const Context& ContextCapabilities() const { return *this; }
  const Context& GetCapabilities() const { return *this; }
  Context* SharedImageInterface() { return this; }
};
struct MojoGpuVideoAcceleratorFactories {
  Context* context_provider_;
  struct {
    bool hdr = false;
    bool IsHDR() const { return hdr; }
  } rendering_color_space_;
  bool CheckContextLost() const { return context_provider_->lost; }
  Fmt VideoFrameOutputFormat(media::VideoPixelFormat);
};
SELECTOR
int main() {
  Context c;
  MojoGpuVideoAcceleratorFactories gpu{&c, {}};
  for (bool lost : {false, true}) {
    for (bool rg : {false, true}) {
      for (bool nv12 : {false, true}) {
        c.lost = lost;
        c.texture_rg = rg;
        c.supports_ycbcr_nv12_sampling = nv12;
        const auto actual = gpu.VideoFrameOutputFormat(8);
        const bool allow = nv12 || (rg && !IS_OHOS && !IS_CHROMEOS);
        if (actual != (allow && !lost ? Fmt::NV12 : Fmt::UNDEFINED)) {
          std::fprintf(stderr, "8-bit mismatch lost=%d rg=%d nv12=%d\n",
                       lost, rg, nv12);
          return 1;
        }
      }
    }
  }
  // An 8-bit NV12 flag must not change the high-bit-depth decision.
  for (bool nv12 : {false, true}) {
    c = Context{};
    c.supports_ycbcr_nv12_sampling = nv12;
    c.supports_ycbcr_p010_sampling = true;
    gpu.rendering_color_space_.hdr = true;
    if (gpu.VideoFrameOutputFormat(10) != Fmt::P010)
      return 2;
    c.supports_ycbcr_p010_sampling = false;
    c.texture_rg = true;
    if (gpu.VideoFrameOutputFormat(10) != Fmt::UNDEFINED)
      return 3;
    gpu.rendering_color_space_.hdr = false;
    if (gpu.VideoFrameOutputFormat(10) != Fmt::YV12)
      return 4;
    c.image_ab30 = true;
    if (gpu.VideoFrameOutputFormat(10) != Fmt::XB30)
      return 5;
    c.image_ar30 = true;
    if (gpu.VideoFrameOutputFormat(10) != Fmt::XR30)
      return 6;
    if (gpu.VideoFrameOutputFormat(12) != Fmt::YV12)
      return 7;
    c.texture_rg = false;
    if (gpu.VideoFrameOutputFormat(12) != Fmt::UNDEFINED)
      return 8;
  }
  return 0;
}
"""


def check(src):
    text = (src / SOURCE).read_text()
    start = text.index("media::GpuVideoAcceleratorFactories::OutputFormat\n"
                       "MojoGpuVideoAcceleratorFactories::VideoFrameOutputFormat(")
    end = text.index("\n}", start) + 2
    compiler = shutil.which("c++") or shutil.which("g++") or shutil.which("clang++")
    if not compiler:
        raise RuntimeError("A C++17 compiler is required")
    with tempfile.TemporaryDirectory() as work:
        cc = Path(work) / "video_output.cc"
        binary = Path(work) / "video_output"
        cc.write_text(FIXTURE.replace("SELECTOR", text[start:end]))
        for target, ohos, cros in [("OHOS", 1, 0), ("ChromeOS", 0, 1),
                                  ("generic", 0, 0)]:
            subprocess.run([compiler, "-std=c++17", "-Wall", "-Werror",
                            f"-DIS_OHOS={ohos}", f"-DIS_CHROMEOS={cros}",
                            cc, "-o", binary], check=True)
            subprocess.run([binary], check=True)
            print(f"{target} output selection passed (22 cases)")


if __name__ == "__main__":
    check(ROOT / "src")
