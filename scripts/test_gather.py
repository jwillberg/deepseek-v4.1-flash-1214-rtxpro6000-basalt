"""Optional CUDA check for the exact gather code from the prepared Basalt source.

Run after scripts/runtime-source.sh on a build host with nvcc and a free SM120 GPU.
Set CUDA_VISIBLE_DEVICES to select the card.
"""
import argparse
from pathlib import Path
import subprocess
import tempfile


def fixture(source):
    def function(signature):
        start = source.index(signature)
        return source[start:source.index("\n}", start) + 2]

    return ("""#include <cuda_runtime.h>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
""" + function("__global__ void k_gather_host_rows(") + "\n" + function("bool gather_host_rows(") + r"""
#define CUDA_OK(expr) do { auto status = (expr); if (status != cudaSuccess) { \
    fprintf(stderr, "%s failed at %d\n", cudaGetErrorString(status), __LINE__); return 1; } } while (0)
int main() {
    constexpr int width = 5120, rows = 16384, cap = 8334;
    constexpr size_t bytes = width * sizeof(float);
    cudaStream_t stream;
    CUDA_OK(cudaStreamCreateWithFlags(&stream, cudaStreamNonBlocking));
    std::vector<uint32_t> x(rows * width), result((cap + 1) * width);
    std::vector<int32_t> ids(cap);
    for (size_t i = 0; i < x.size(); ++i) x[i] = uint32_t(i * 2654435761u);
    float *in, *out;
    int32_t *map;
    CUDA_OK(cudaMalloc(&in, rows * bytes));
    CUDA_OK(cudaMalloc(&out, (cap + 1) * bytes));
    CUDA_OK(cudaMalloc(&map, cap * sizeof(int32_t)));
    CUDA_OK(cudaMemcpyAsync(in, x.data(), rows * bytes, cudaMemcpyHostToDevice, stream));
    for (int n : {0, 1, 2, 17, 384, 8334}) {
        for (int i = 0; i < n; ++i)
            ids[i] = i % 7 == 0 ? rows - 1 : (i % 5 == 0 ? 0 : (i * 193) % rows);
        CUDA_OK(cudaMemcpyAsync(map, ids.data(), n * sizeof(int32_t), cudaMemcpyHostToDevice, stream));
        CUDA_OK(cudaMemsetAsync(out, 0xab, (n + 1) * bytes, stream));
        if (!gather_host_rows(in, map, out, n, width, stream)) return 2;
        CUDA_OK(cudaMemcpyAsync(result.data(), out, (n + 1) * bytes, cudaMemcpyDeviceToHost, stream));
        CUDA_OK(cudaStreamSynchronize(stream));
        for (int i = 0; i < n; ++i)
            if (memcmp(result.data() + i * width, x.data() + ids[i] * width, bytes)) return 3;
        for (int i = n * width; i < (n + 1) * width; ++i)
            if (result[i] != 0xababababu) return 4;
        printf("rows=%d width=%d bits and guard row verified\n", n, width);
    }
    CUDA_OK(cudaFree(map));
    CUDA_OK(cudaFree(out));
    CUDA_OK(cudaFree(in));
    CUDA_OK(cudaStreamDestroy(stream));
}
""")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--emit", type=Path, help="write standalone CUDA source without compiling")
    args = parser.parse_args()
    tree = Path(Path(".build/runtime-source").read_text().strip())
    code = fixture((tree / "src/models/deepseek41/prefill_ffn.cu").read_text())
    if args.emit:
        args.emit.write_text(code)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "gather.cu"
            src.write_text(code)
            exe = src.with_suffix("")
            subprocess.run(["nvcc", "-arch=sm_120", "-std=c++17", "-O2", str(src), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True)
