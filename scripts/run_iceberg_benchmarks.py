"""
CLI runner for Apache Iceberg write optimization benchmarks.
Executes benchmarks across dataset sizes and formats results into Markdown tables.
"""
import sys
import os
import platform
from jobmarket.spark.iceberg_benchmarks import IcebergBenchmarkHarness

def main():
    print("=" * 80)
    print("=== APACHE ICEBERG WRITE OPTIMIZATION BENCHMARK RUNNER ===")
    print("=" * 80)
    print(f"OS: {platform.system()} {platform.release()} ({platform.version()})")
    print(f"CPU Architecture: {platform.machine()}")
    print(f"CPU Core Count: {os.cpu_count()}")
    print(f"Python: {platform.python_version()}")
    print("-" * 80)

    harness = IcebergBenchmarkHarness()
    # Benchmark across 500, 5,000, and 25,000 dataset sizes
    sizes = [500, 5000, 25000]
    print(f"Executing benchmarks for dataset sizes: {sizes}...")
    
    results = harness.run_comprehensive_benchmarks(dataset_sizes=sizes)

    print("\n" + "=" * 80)
    print("=== BENCHMARK RESULTS TABLE ===")
    print("=" * 80)
    header = (
        "| Dataset Size | Workload Scenario | Strategy | Duration (s) | "
        "Peak RAM (MB) | Bytes Written | Data Files | Correctness |"
    )
    separator = "|---:|---|---|---:|---:|---:|---:|:---:|"
    print(header)
    print(separator)

    for r in results:
        status = "**PASS**" if r.correctness_passed else "**FAIL**"
        row = (
            f"| {r.dataset_size:,} | {r.workload_type} | {r.strategy_name} | "
            f"{r.duration_seconds:.4f}s | {r.peak_memory_mb:.2f} MB | "
            f"{r.bytes_written:,} B | {r.data_files_created} | {status} |"
        )
        print(row)

    print("-" * 80)
    print(f"Total benchmark executions completed: {len(results)}")

if __name__ == "__main__":
    main()
