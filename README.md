# MANTRA: Energy Measurement for Language-Model Agents

Python software for measuring how much CPU and GPU energy language-model
agents use to complete coding and data-analysis tasks. It records model calls,
tool use and task results, including failed attempts. It builds on the
[A-LEMS](https://github.com/deepakpanigrahy03/a-lems) platform.

## Papers

This repository contains code for two papers:

| Paper | Question | Setup and code | Downloads |
| --- | --- | --- | --- |
| [*Measuring the Energy Cost of Completing Tasks with Quantized Language-Model Agents*](https://arxiv.org/abs/2610.32417) | Does the precision that is cheaper per token also complete tasks with less energy? | [`paper-1`](https://github.com/stephen122204/mantra-energy/tree/paper-1) | [Paper 1 release](https://github.com/stephen122204/mantra-energy/releases/tag/v1.0.0-paper1) |
| [*Understanding the Energy Cost of Quantized Agents on Shared GPUs*](https://arxiv.org/abs/2610.41672) | Which model precision uses less energy per completed task when agents share a GPU? | [`paper-2`](https://github.com/stephen122204/mantra-energy/tree/paper-2) | [Paper 2 release](https://github.com/stephen122204/mantra-energy/releases/tag/v1.0.0-paper2) |

Use each paper's branch for its setup instructions. Paper 1's release includes
code and experiment records. Paper 2's release includes Devstral experiment
code and a download guide.

## Install

Clone the repository:

```bash
git clone https://github.com/stephen122204/mantra-energy.git
cd mantra-energy
```

Create a Python 3.11 environment and install the study dependencies:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-study.txt
```

Optional task dependencies are in `requirements-task-screen.txt` and
`studies/energy_diagnosis/moe/requirements-query.txt`. Measured runs need a
Linux node with an NVIDIA GPU, readable powercap (RAPL) counters, Docker for
repository tasks, and a model server (llama.cpp for Paper 1, vLLM 0.10.2 for
Paper 2).

## Check the installation

Check the installation with simulated model responses and energy readings.
This test needs no GPU or model download:

```bash
python -m studies.energy_diagnosis.moe.run --mode fixture --output output/fixture
```

`output/fixture/summary.json` contains the simulated outcomes and measurement
checks. Run the automated software tests with:

```bash
python -m pytest -q tests/test_business_workload.py tests/test_moe_query_workload.py tests/test_paper2_cohort.py
python scripts/check_energy_diagnosis_setup.py
```

## Paper 1: one agent, 4-bit versus 8-bit

The software runs one agent on one task at a chosen model precision, then
checks its answer and records the energy used. The experiment settings specify
the tasks, repeated attempts, random seeds, and limits on turns, tokens and time.
Saved records include model and tool calls, token counts, energy readings and
correctness checks, including failed attempts.

See the [Paper 1 setup guide](https://github.com/stephen122204/mantra-energy/tree/paper-1)
for installation, hardware requirements and the available results. The
[release page](https://github.com/stephen122204/mantra-energy/releases/tag/v1.0.0-paper1)
provides separate code downloads for Qwen and Devstral, along with the saved
experiment records.

## Paper 2: many agents sharing one GPU

The software runs agents together on one vLLM model server, checks their task
answers, and measures CPU and GPU energy use. Experiment settings specify the
model precision, number of agents, tasks and time limits.

See the [Paper 2 setup guide](https://github.com/stephen122204/mantra-energy/tree/paper-2)
for installation and the
[experiment guide](https://github.com/stephen122204/mantra-energy/blob/paper-2/studies/paper2/cohort/README.md)
for running measurements. The
[release page](https://github.com/stephen122204/mantra-energy/releases/tag/v1.0.0-paper2)
provides the Devstral code and download instructions.

The full experiment data, settings and task files, analysis scripts, and
Qwen3.5-9B code are not included. These are needed to recreate all paper figures.

## Repository Layout

- `core/`: energy readers (powercap, NVML), sampling and measurement windows.
- `studies/energy_diagnosis/`: Paper 1 agent code, tasks, correctness checks and experiment tools.
- `studies/paper2/`: Paper 2 shared-GPU experiments, model serving and task setup.
- `tests/`: software tests for both studies.
- `scripts/`: setup checks, machine setup and data tools.
- `alems/`, `gui/`, `dashboard/`, `server.py`, `config/`, `migrations/`, `queries/`: the A-LEMS platform (database, dashboard and API), described in [docs/alems-platform.md](docs/alems-platform.md).
- `docs/`: platform documentation.

## Releases

| Release | Downloads |
| --- | --- |
| [Paper 1](https://github.com/stephen122204/mantra-energy/releases/tag/v1.0.0-paper1) | Qwen and Devstral code, experiment records and download guide |
| [Paper 2](https://github.com/stephen122204/mantra-energy/releases/tag/v1.0.0-paper2) | Devstral code, download guide and file checksums |

## Citation

Cite the paper for the study you use.

For shared-GPU serving, cite Paper 2:

```bibtex
@misc{abkin2026understanding,
  title         = {Understanding the Energy Cost of Quantized Agents on Shared GPUs},
  author        = {Abkin, Stephen and Flesher, Alex and Yang, Aldric and Kodarapu, Nitheesh and Panigrahy, Deepak and Houngninou, David Kebo},
  year          = {2026},
  eprint        = {2610.41672},
  archivePrefix = {arXiv},
  primaryClass  = {cs.PF},
  doi           = {10.48550/arXiv.2610.41672},
  url           = {https://arxiv.org/abs/2610.41672}
}
```

For the single-agent study, cite Paper 1. Preprint: https://arxiv.org/abs/2610.32417

```bibtex
@misc{abkin2026measuring,
  title         = {Measuring the Energy Cost of Completing Tasks with Quantized Language-Model Agents},
  author        = {Abkin, Stephen and Yang, Aldric and Flesher, Alex and Kodarapu, Nitheesh and Panigrahy, Deepak and Tyagi, Aakash and Houngninou, David Kebo},
  year          = {2026},
  eprint        = {2610.32417},
  archivePrefix = {arXiv},
  primaryClass  = {cs.PF},
  doi           = {10.48550/arXiv.2610.32417},
  url           = {https://arxiv.org/abs/2610.32417}
}
```

The software is distributed under the [MIT license](LICENSE).

## Acknowledgments

The measurement platform is based on [A-LEMS](https://github.com/deepakpanigrahy03/a-lems)
by Deepak Panigrahy. Experiments ran on bare-metal NVIDIA A100 nodes provided
by [Chameleon Cloud](https://www.chameleoncloud.org).
