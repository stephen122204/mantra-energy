# Understanding the Energy Cost of Quantized Agents on Shared GPUs

Code for the [preprint](https://arxiv.org/abs/2610.41672) by Stephen Abkin, Alex Flesher,
Aldric Yang, Nitheesh Kodarapu, Deepak Panigrahy and David Kebo Houngninou.
Alex Flesher and Aldric Yang contributed equally.

The software runs independent agents against one shared model server, checks
whether their tasks succeed, and measures CPU-package and GPU-board energy for
the group. It supports live agent runs, replay of recorded model calls, and
controls on the memory available to the model server's cache. Failed attempts
and server failures remain in the recorded outcomes.

The paper studies BF16, W8A8 and W4A16 precision with Devstral Small 1.1 and
Qwen3.5-9B on NVIDIA A100 GPUs with 40 or 80 GB of memory. This public branch
provides the Devstral cohort runner and its software tests. See
[Available code and records](#available-code-and-records) for its scope.

## Install

```bash
git clone --branch paper-2 https://github.com/stephen122204/mantra-energy.git paper-2
cd paper-2
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-study.txt
```

Additional task dependencies are listed in `requirements-task-screen.txt`.
GPU serving uses vLLM 0.10.2, Transformers 4.56.2 and mistral_common 1.8.5.
The [node setup script](studies/paper2/cohort/node/setup_node.sh) records these
versions and the Devstral checkpoint revisions.

## Try it without a GPU

Run the cohort software checks with simulated counter samples and HTTP
responses. No model download or GPU is needed:

```bash
python -m pytest -q -rs tests/test_paper2_*.py
```

These checks cover energy integration, request handling, task outcomes,
record integrity and campaign validation. Cases that need the Devstral tokenizer
are skipped unless `mistral_common` and `PAPER2_TEKKEN` are available. Linux
isolation and real-server checks must run on the measurement node. Fixture
results are software checks, rather than measurements of a language model.

## Measure a model

Real runs need a Linux machine with an NVIDIA GPU, readable RAPL CPU-package
and NVML GPU-board counters, model weights, and a qualified task environment.
Repository-repair tasks use Docker and the Linux isolation described in the
[cohort runner guide](studies/paper2/cohort/README.md).

That guide covers node setup, calibration plans, task qualification, live runs,
replay, campaign collection and the files each cohort writes. A plan specifies
the precision, admission limit, task instances, seeds and time limits. Validate
it with `pilot --dry-run` before starting measurements. The supplied plan
builder creates calibration tasks. It does not reconstruct the paper's frozen
evaluation campaign.

Measurements cover CPU packages and the GPU board. Model loading and task
verification are outside the cohort measurement interval, which closes after
the server drains. See the paper for the experimental boundary and analysis.

## Available code and records

The [Paper 2 release](https://github.com/stephen122204/mantra-energy/releases/tag/v1.0.0-paper2)
provides the recorded execution source, a download guide, provenance and
SHA-256 checksums. The existing `paper2-exec-d554bd1` tag identifies that source.
Its name preserves the original experiment revision. Its current Git commit is
`a3cd217f413f45bca21bc9bd0a7ee2a14c0342c9` following the repository's history cleanup.

This package does **not** contain the paper's full campaign measurements,
frozen evaluation plans and prepared tasks, final figure-generation analysis,
or the Qwen3.5-9B serving integration. Those are required to regenerate all
reported figures. The preliminary V100 results under `studies/paper2/results/`
are fixed-request experiments from an earlier setup, rather than the A100
agent results reported in this paper. Paper 1's release records are a separate
study and do not fill these gaps.

## Find the implementation

| Directory | Contents |
| --- | --- |
| `studies/paper2/cohort/` | Shared-server agent execution, replay, counters, telemetry and campaign collection |
| `studies/energy_diagnosis/moe/` | Agent loop, tools, generated tasks and correctness checks reused by the cohort runner |
| `core/` | CPU and GPU energy readers and sampling |
| `tests/test_paper2_*.py` | Cohort software checks |
| `studies/paper2/phase_bench/` | Earlier fixed-request energy benchmarks |

The [study guide](studies/paper2/README.md) distinguishes the paper runtime from
the earlier benchmark material. For the single-agent study, use
[Paper 1](https://github.com/stephen122204/mantra-energy/tree/paper-1).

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
