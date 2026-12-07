# GPU/CUDA Inference Experiment

This experiment demonstrates NVIDIA GPU computation and pretrained
neural-network inference in a separate Docker environment.

## Requirements

- CUDA-compatible NVIDIA GPU and compatible host driver.
- Docker with NVIDIA GPU access.
- On Windows, Docker Desktop using the WSL 2 backend.

## Execute

From the repository root:

    bash gpu/run_benchmark.sh

The first execution downloads pretrained ResNet-18 weights.
Results and cached model weights are stored under .local/gpu/.

## Methodology

- PyTorch 2.8.0 and CUDA 12.6.
- Torchvision 0.23.0.
- Pretrained ResNet-18 ImageNet weights.
- FP32 with TF32 disabled.
- Batch sizes 1 and 16.
- Five warm-up and twenty measured iterations per configuration.
- Four CPU threads.
- CUDA synchronization and numerical equivalence checks.

## Verified results

| Batch | CPU mean latency | GPU mean latency | Speedup |
|---|---:|---:|---:|
| 1 | 13.33 ms | 2.07 ms | 6.44x |
| 16 | 211.99 ms | 12.83 ms | 16.53x |

Results are from the second benchmark execution on an RTX 4050
Laptop GPU. Both executions passed numerical validation.

See ../docs/evidence/phase-i-gpu-inference.json.

## Limitations

Synthetic inputs are used. This is not an accuracy evaluation.
Timing excludes model loading and host-device transfers.
The CPU baseline is restricted to four threads.
GPU power telemetry contained unreliable values.

This experiment is independent of the CPU-based predictive
maintenance API. Kubernetes GPU scheduling is not implemented.
