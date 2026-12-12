# Measuring the Energy Cost of Completing Tasks with Quantized Language-Model Agents

Code and experiment records for the paper of the same name. The software runs
coding and data-analysis agents, checks whether they complete their tasks
correctly, and measures the energy used by the CPU and GPU. It compares energy
per output token with energy per correctly completed task, counting the energy
spent on failed attempts as well.

The study covers 29 tasks in six families and compares 4-bit and 8-bit versions
of Qwen3-30B-A3B and Devstral Small 2, served by llama.cpp on NVIDIA A100 GPUs.
Task checks are kept separate from the files the agent can access.

## Choose the code and data

This branch contains the Qwen implementation. The Devstral implementation has
separate tool-call handling and is available from the
[release downloads](https://github.com/stephen122204/mantra-energy/releases/tag/v1.0.0-paper1).
The release also includes records for 2,747 attempts across seven sets of
experiments, available experiment settings, and a guide to the downloads.

## Install

Clone this branch and install the Python dependencies:

```bash
git clone --branch fix/task-meter-validation https://github.com/stephen122204/mantra-energy.git paper-1
cd paper-1
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-study.txt
```

Additional dependencies for particular tasks are listed in
`requirements-task-screen.txt` and
`studies/energy_diagnosis/moe/requirements-query.txt`.

## Try it without a GPU

The following test uses simulated model responses and energy readings to check
that the software runs and saves its results. It does not download a model:

```bash
python -m studies.energy_diagnosis.moe.run --mode fixture --output ../fixture
```

Open `../fixture/summary.json` to inspect the recorded outcomes. These are
test results, not measurements of a real model.

## Measure a model

Real measurements require a Linux machine with an NVIDIA GPU, access to CPU
energy counters through RAPL and GPU counters through NVML, model weights, and
llama.cpp. The measurements cover CPU packages and the GPU board. They
exclude the rest of the power drawn at the wall.

Repository repair needs Linux with Landlock ABI 4 or later and a separate
clean NetworkX 3.4.2 checkout at commit
`2acf1590f82757c01a57b81b8c5dfb79e60aa416`. Point `ALEMS_NETWORKX_SOURCE`
at that checkout and `ALEMS_REPO_TOOL_PYTHON` at an absolute interpreter path
with the study and task-screen dependencies. Run the repository checks before
using the workload on a new host.

```bash
python -m pytest -q -rs tests/test_repo_workload.py \
  tests/test_repo_external_oracle.py tests/test_repo_verification_boundary.py
```

An experiment configuration specifies the model, tasks, repeated attempts,
random seeds, and limits on turns, generated tokens and execution time. Follow
[the experiment-running guide](studies/energy_diagnosis/CAMPAIGN_OPERATIONS.md)
for preparing the machine and running a configured experiment. Download model
weights and benchmark inputs separately under their respective licenses.

The software saves model and tool calls, token counts, energy readings and task
check results. Failed or interrupted attempts are retained with their reasons.

### Validate the measurement path

The original release downloads predate these checks. Run the portable tests
from this checkout with the study dependencies installed.

```bash
python -m pytest -q tests/test_measurement_session.py tests/test_node_measurement.py \
  tests/test_moe_window_audit.py tests/test_llamacpp_stream.py \
  tests/test_study_source.py tests/test_verification_artifact.py
```

Keep native outputs outside the clean Git checkout. The runner records the
revision of its own source tree. A simulated run from an unpacked archive
records a null object ID (40 zeros) and unknown working-tree state.

The completion client checks generated token IDs against server counts and
checks prompt tokens against new and reused tokens. For llama.cpp revision
`fcc891545b0f06de346d8f67d1e6c61f9bf0e777`, apply the included
[streaming fix](studies/energy_diagnosis/moe/patches/llama-stream-token-ids.patch)
to a clean checkout at that revision. It retains IDs buffered during partial
UTF-8 output. The upstream code uses the [MIT license](studies/energy_diagnosis/moe/licenses/llama.cpp-MIT.txt).

```bash
server=/path/to/llama.cpp
patch_file="$PWD/studies/energy_diagnosis/moe/patches/llama-stream-token-ids.patch"
git -C "$server" apply --check "$patch_file"
git -C "$server" apply "$patch_file"
cmake -S "$server" -B "$server/build" -DGGML_CUDA=ON -DCMAKE_BUILD_TYPE=Release
cmake --build "$server/build" --target llama-server
```

The runner marks new native llama.cpp chat manifests with
`stream_accounting: token-ids-v1`. The pilot audit compares the saved text,
prompt and completion counts, output limit and stop reason across the server
report, adapter and model record. Older manifests support only the evidence
they originally recorded.

Point `server_bin` at the rebuilt binary. Record the build options and hashes
of the patch and executable. Confirm the serving GPU UUID matches the NVML
device and every expected CPU package is readable. Check placement, token
counts, tool execution, grading and counter coverage on the target machine.

In `summary.json`, each setting's `initialized_model.energy` reports values
by domain. Use `task_joules` and `task_joules_per_success` for execution
after startup through the last task checkpoint. This includes failed attempts.
The existing initialized totals also include `verifier_joules`. Missing
readings leave the corresponding totals unavailable. Zero verified successes
leave cost per success undefined. A checker exception or non-Boolean verdict
is an infrastructure failure. A wrong answer is an observed task outcome.

Require the raw window and protocol audits before using a summary. They
check recorded evidence. Sensor calibration and whole-system power require
separate measurements.

## Read the saved results

Download `paper1-processed-artifacts-9e564de.tar.gz` from the release page.
It contains CSV files with one row per attempt, along with the available
experiment settings and machine checks. The release also provides:

- `provenance.json` describes which machine, model, settings and code version
  are associated with each experiment, and identifies missing records.
- `VALIDATION.md` lists the checks performed on the packaged files.
- `SHA256SUMS` lets you check that downloaded files match the release.

Recreating all paper figures still requires raw measurement logs, some original
settings and analysis scripts, and a mapping from saved experiments to figures.
The recorded configurations identify intended code versions; the version used
for every individual attempt has not been verified.

## Find the implementation

| Directory | Contents |
| --- | --- |
| `studies/energy_diagnosis/moe/` | Agent execution, model integration, tasks and correctness checks |
| `studies/energy_diagnosis/diagnostics/` | Experiment scheduling and validation tools |
| `core/` | CPU and GPU energy readers and sampling |
| `tests/` | Automated software tests |

The underlying measurement platform is described in
[the A-LEMS documentation](docs/alems-platform.md).

## Citation

Preprint: https://arxiv.org/abs/2610.32417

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
