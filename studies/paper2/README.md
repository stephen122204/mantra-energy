# Shared-GPU agent experiments

Code for [Understanding the Energy Cost of Quantized Agents on Shared GPUs](https://arxiv.org/abs/2610.41672).
See the [setup guide](../../README.md) for installation and downloads.

## Run an experiment

The [experiment guide](cohort/README.md) explains how to run agents together
on a vLLM model server and measure their CPU and GPU energy use. The code
includes Devstral Small 1.1 at BF16, W8A8 and W4A16 precision.

| File or directory | What it does |
| --- | --- |
| `cohort/pilot.py` | Runs an experiment and saves its results |
| `cohort/campaign.py` | Splits experiments across machines and collects the results |
| `cohort/make_plan.py` | Creates settings for an initial Devstral test |
| `cohort/node/` | Sets up a machine and downloads model weights |

## Other files

`phase_bench/` and `results/v100-20261016/` contain earlier Qwen3-8B tests
using llama.cpp on a V100. They measure individual model requests and GPU
energy only. They are separate from the A100 agent experiments in the paper.

`tasks/` contains benchmark lists and setup scripts from earlier tests.
See [`tasks/SOURCES.md`](tasks/SOURCES.md) for their sources and licenses.
