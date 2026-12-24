# PowerIO source-terminal ownership candidate

The pandapower writer can represent one source transformer's end charging as two native shunts. This patch attaches those generated rows to the corresponding source branch end in the element-map sidecar. A physical bus shunt stays independent. Two parallel transformers exercise all four source/device/end assignments.

The original [v0.12.5 source and measured native parity](https://github.com/SufianTA/PowerAgentBench/blob/gridwork-acpf-solver-v1/gridwork-acpf/conformance/charging/POWERIO_PATCH.md) provide the earlier technical evidence. This port targets [33533b1b on the original PowerIO main](https://github.com/eigenergy/powerio/tree/33533b1b697b36e6d905f1d9324c9fe2bb6a4b89). It changes the element-map and the pandapower writer. Rust source was formatted with rustfmt 1.11.0-stable, edition 2024.

Run from this directory with Rust/Cargo and Python 3 in a fresh checkout. The program applies the upstream-style native regression alone, verifies the stock map omits the ownership field, then applies the complete patch and verifies the measured native map. This leaves the patched disposable checkout available for the owner's full checks.

```sh
git clone https://github.com/eigenergy/powerio.git native
git -C native checkout --detach 33533b1b697b36e6d905f1d9324c9fe2bb6a4b89
python qualify.py native
cd native
cargo fmt --all --check
bash scripts/ci-clippy.sh
cargo test --locked
cargo test --locked -p powerio-capi
```

The additive sidecar field is an API design decision. The [upstream contributor guide](https://github.com/eigenergy/powerio/blob/33533b1b697b36e6d905f1d9324c9fe2bb6a4b89/CONTRIBUTING.md) requests design discussion before a review PR. The original project's MIT and Apache license texts accompany its patch.
