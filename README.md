# Understanding the Energy Cost of Quantized Agents on Shared GPUs

Code for the [paper](https://arxiv.org/abs/2610.41672) by Stephen Abkin,
Alex Flesher, Aldric Yang, Nitheesh Kodarapu, Deepak Panigrahy and
David Kebo Houngninou. Alex Flesher and Aldric Yang contributed equally.

The software runs coding and data-analysis agents together on one GPU,
checks whether they complete their tasks, and measures the energy used by
the CPU and GPU. It compares model precision and the number of agents running
at once, counting energy spent on failed attempts as well.

The paper studies Devstral Small 1.1 and Qwen3.5-9B on NVIDIA A100 GPUs with
40 or 80 GB of memory. This branch contains the Devstral implementation.

## Install

```bash
git clone --branch paper-2 https://github.com/stephen122204/mantra-energy.git paper-2
cd paper-2
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-study.txt
```

Additional dependencies for particular tasks are listed in
`requirements-task-screen.txt`.

## Try it without a GPU

Run the software tests with simulated model responses and energy readings:

```bash
python -m pytest -q -rs tests/test_paper2_*.py
```

No GPU or model download is needed. Some tests are skipped unless the Devstral
tokenizer is available through `mistral_common` and `PAPER2_TEKKEN`.

## Measure a model

Real measurements require a Linux machine with an NVIDIA GPU, access to CPU
energy counters through RAPL and GPU counters through NVML, and model weights.
Repository-repair tasks also require Docker. The Devstral setup uses vLLM
0.10.2, Transformers 4.56.2 and mistral_common 1.8.5.

Follow the [experiment guide](studies/paper2/cohort/README.md) to set up the
machine and run an experiment. The settings specify the model precision,
number of agents, tasks, random seeds and time limits. The software saves
model calls, tool use, task results and energy readings, including failed
attempts.

Measurements cover the CPU packages and GPU board. They begin after the model
is loaded and end when its pending requests finish. Task answers are checked
after the measurement ends.

## Downloads

The [release page](https://github.com/stephen122204/mantra-energy/releases/tag/v1.0.0-paper2)
provides the Devstral experiment code, a download guide and file checksums.

The full experiment data, settings and task files, analysis scripts, and
Qwen3.5-9B code are not included. These are needed to recreate all paper figures.

## Find the implementation

| Directory | Contents |
| --- | --- |
| `studies/paper2/cohort/` | Runs agents together, measures energy and repeats saved model calls |
| `studies/energy_diagnosis/moe/` | Agent execution, tools, tasks and correctness checks |
| `core/` | CPU and GPU energy readers and sampling |
| `tests/test_paper2_*.py` | Software tests for shared-GPU experiments |

See the [study guide](studies/paper2/README.md) for the earlier benchmark files
also stored here. The single-agent study has its own
[Paper 1 branch](https://github.com/stephen122204/mantra-energy/tree/paper-1).

## Citation

Preprint: https://arxiv.org/abs/2610.41672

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

The software is distributed under the [MIT license](LICENSE).

## Acknowledgments

The measurement platform builds on
[A-LEMS](https://github.com/deepakpanigrahy03/a-lems) by Deepak Panigrahy.
Experiments used bare-metal NVIDIA A100 nodes provided by
[Chameleon Cloud](https://www.chameleoncloud.org). Model weights and benchmark
inputs retain their respective licenses.
