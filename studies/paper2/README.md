# Shared agent serving

Runtime for [Understanding the Energy Cost of Quantized Agents on Shared GPUs](https://arxiv.org/abs/2610.41672).
Start with the [root setup guide](../../README.md) for installation, software
checks, the paper citation and release downloads.

## Paper runtime

[`cohort/`](cohort/README.md) runs independent agent sessions on a persistent
vLLM server. It records CPU-package and GPU-board energy, model requests, tool
activity, task outcomes and server telemetry. It also supports fixed-call
replay and cache-capacity controls. The public implementation includes the
Devstral Small 1.1 configurations at BF16, W8A8 and W4A16.

| Path | Purpose |
| --- | --- |
| `cohort/pilot.py` | Bounded live and replay driver, including task preparation and a dry-run mode |
| `cohort/campaign.py` | Campaign sharding, node binding and collection with integrity checks |
| `cohort/make_plan.py` | Devstral calibration-plan builder, rather than the frozen paper evaluation plan |
| `cohort/node/` | Node setup, checkpoint pins and execution helpers |
| `../../tests/test_paper2_*.py` | Software tests with simulated responses and counter samples |

The complete paper also studies Qwen3.5-9B. Its integration, the final analysis,
frozen evaluation inputs and full campaign records are not included in this
public package. See the root guide for reproduction limits.

## Earlier benchmark material

`phase_bench/` and `results/v100-20261016/` contain earlier Qwen3-8B
fixed-request benchmarks using llama.cpp on a V100 and GPU-board energy only.
The saved files and checksums retain their original identifiers. These are
preliminary measurements, rather than the A100 agent results in the paper.

`tasks/` contains external benchmark metadata, selection manifests and setup
helpers from earlier task-suite exploration. Their presence does not mean all
listed benchmarks were used in the published study. The paper describes the
reported workload, and the campaign's frozen plans are needed to reconstruct it.
Model and benchmark licenses are recorded in [`tasks/SOURCES.md`](tasks/SOURCES.md).
