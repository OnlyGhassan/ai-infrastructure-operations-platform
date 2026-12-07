import copy
import hashlib
import json
import math
import statistics
import time

from datetime import datetime, timezone
from pathlib import Path

import torch
import torchvision

from torchvision.models import resnet18, ResNet18_Weights

assert torch.cuda.is_available()
assert torch.cuda.device_count() >= 1

torch.manual_seed(42)
torch.set_num_threads(4)
torch.set_num_interop_threads(1)

torch.backends.cuda.matmul.allow_tf32 = False
torch.backends.cudnn.allow_tf32 = False
torch.backends.cudnn.benchmark = False

DEVICE = torch.device("cuda:0")
MIB = 1024 ** 2

properties = torch.cuda.get_device_properties(DEVICE)

report = {
    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    "gpu_name": properties.name,
    "gpu_memory_bytes": properties.total_memory,
    "compute_capability": list(
        torch.cuda.get_device_capability(DEVICE)
    ),
    "torch_version": torch.__version__,
    "torchvision_version": torchvision.__version__,
    "cuda_runtime": torch.version.cuda,
    "cpu_threads": torch.get_num_threads(),
    "precision": "float32",
    "tf32_enabled": False,
}

print("GPU:", properties.name)
print("CUDA:", torch.version.cuda)

print("\n=== CUDA NUMERICAL VALIDATION ===")

with torch.inference_mode():
    a = torch.randn(1024, 1024)
    b = torch.randn(1024, 1024)

    cpu_result = a @ b

    gpu_a = a.to(DEVICE)
    gpu_b = b.to(DEVICE)

    gpu_result = gpu_a @ gpu_b

    torch.cuda.synchronize()

    assert gpu_result.is_cuda

    torch.testing.assert_close(
        cpu_result,
        gpu_result.cpu(),
        rtol=0.002,
        atol=0.002,
    )

    max_error = (
        cpu_result - gpu_result.cpu()
    ).abs().max().item()

    report["cuda_computation"] = {
        "status": "PASS",
        "operation": "Matrix multiplication",
        "matrix_size": 1024,
        "maximum_absolute_error": max_error,
        "output_device": str(gpu_result.device),
    }

    del gpu_a, gpu_b, gpu_result
    del a, b, cpu_result

torch.cuda.empty_cache()

print("CUDA numerical validation: PASS")
print("Maximum absolute error:", max_error)

print("\n=== LOAD PRETRAINED MODEL ===")

weights = ResNet18_Weights.IMAGENET1K_V1

cpu_model = resnet18(weights=weights).eval()

gpu_model = copy.deepcopy(cpu_model).to(DEVICE).eval()

assert next(gpu_model.parameters()).is_cuda

checkpoint = (
    Path(torch.hub.get_dir())
    / "checkpoints"
    / weights.url.rsplit("/", 1)[-1]
)

checkpoint_hash = hashlib.sha256(
    checkpoint.read_bytes()
).hexdigest()

assert checkpoint_hash.startswith("f37072fd")

report["model"] = {
    "architecture": "ResNet-18",
    "weights": str(weights),
    "weights_url": weights.url,
    "weights_sha256": checkpoint_hash,
    "parameters": sum(
        p.numel() for p in cpu_model.parameters()
    ),
    "input_type": "Synthetic tensors",
    "input_shape": [3, 224, 224],
}

print("Model parameters:", report["model"]["parameters"])
print("Weights SHA-256:", checkpoint_hash)

WARMUP = 5
ITERATIONS = 20

def benchmark(model, inputs, is_gpu):
    samples = []

    with torch.inference_mode():
        for _ in range(WARMUP):
            model(inputs)

        if is_gpu:
            torch.cuda.synchronize()
            torch.cuda.reset_peak_memory_stats()

        for _ in range(ITERATIONS):
            if is_gpu:
                torch.cuda.synchronize()

            started = time.perf_counter()

            output = model(inputs)

            if is_gpu:
                torch.cuda.synchronize()

            elapsed = (
                time.perf_counter() - started
            ) * 1000

            samples.append(elapsed)

        assert torch.isfinite(output).all().item()

    sorted_samples = sorted(samples)
    p95_index = math.ceil(0.95 * len(samples)) - 1

    result = {
        "warmup_iterations": WARMUP,
        "measured_iterations": ITERATIONS,
        "mean_ms": statistics.mean(samples),
        "median_ms": statistics.median(samples),
        "p95_ms": sorted_samples[p95_index],
        "throughput_images_per_second": (
            inputs.shape[0] * 1000
            / statistics.mean(samples)
        ),
    }

    if is_gpu:
        result.update({
            "peak_allocated_memory_mib": (
                torch.cuda.max_memory_allocated() / MIB
            ),
            "peak_reserved_memory_mib": (
                torch.cuda.max_memory_reserved() / MIB
            ),
        })

    return result

report["inference_benchmarks"] = []

for batch_size in (1, 16):
    print(f"\n=== BATCH SIZE {batch_size} ===")

    cpu_input = torch.randn(batch_size, 3, 224, 224)
    gpu_input = cpu_input.to(DEVICE)

    with torch.inference_mode():
        cpu_output = cpu_model(cpu_input)
        gpu_output = gpu_model(gpu_input)

    assert gpu_output.is_cuda
    assert gpu_output.shape == (batch_size, 1000)

    torch.testing.assert_close(
        cpu_output,
        gpu_output.cpu(),
        rtol=0.001,
        atol=0.001,
    )

    agreement = (
        cpu_output.argmax(dim=1)
        == gpu_output.cpu().argmax(dim=1)
    ).float().mean().item()

    assert agreement == 1.0

    cpu_stats = benchmark(
        cpu_model, cpu_input, False
    )

    gpu_stats = benchmark(
        gpu_model, gpu_input, True
    )

    result = {
        "batch_size": batch_size,
        "output_shape": list(gpu_output.shape),
        "numerical_validation": "PASS",
        "top1_agreement": agreement,
        "cpu": cpu_stats,
        "gpu": gpu_stats,
        "gpu_speedup": (
            cpu_stats["mean_ms"] / gpu_stats["mean_ms"]
        ),
    }

    report["inference_benchmarks"].append(result)

    print(json.dumps(result, indent=2))

    del cpu_input, gpu_input
    del cpu_output, gpu_output

    torch.cuda.empty_cache()

print("\n=== GPU MEMORY OBSERVATION ===")

report["memory_observation"] = {
    "allocated_mib": (
        torch.cuda.memory_allocated() / MIB
    ),
    "reserved_mib": (
        torch.cuda.memory_reserved() / MIB
    ),
}

print(json.dumps(report["memory_observation"], indent=2))

report["status"] = "PASS"
report["limitations"] = [
    "Synthetic inputs; no image classification accuracy assessment.",
    "Timing excludes model loading and host-device transfers.",
    "CPU baseline restricted to four threads.",
    "Single laptop and single GPU.",
    "PyTorch allocator memory is not total device memory.",
    "Separate experiment from CPU-based predictive maintenance API.",
]

path = Path("/evidence/gpu-inference.json")

path.write_text(json.dumps(report, indent=2) + "\n")

print("\nGPU-02 numerical validation: PASS")
print("GPU-03 pretrained model inference: PASS")
print("Evidence saved:", path)
