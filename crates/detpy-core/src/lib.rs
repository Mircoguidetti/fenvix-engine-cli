//! detpy core: deterministic execution of Python tests (Level 0).
//!
//! * [`event`]: what is observed.
//! * [`fingerprint`]: hash chain over events, per test.
//! * [`recorder`]: per-test recording + streaming trace output.
//! * [`trace`]: on-disk trace format (JSONL).
//! * [`verify`]: cross-run comparison, divergence location and classification.
//! * [`order`]: reproducible hierarchical shuffle and seed derivation.
//! * [`cassette`]: recorded network conversations for record/replay.
//! * [`cache`]: result-cache vocabulary (key, policy, storage).
//! * [`proof`]: cache with proof: per-test recorded inputs, reuse check, receipt.
//! * [`deps`]: data dependency kinds beyond file contents (`m:`, `r:`, `e:`, `t:`, `c:`) and Vite glob bases.
//! * [`treehash`]: content digest of directory trees (runtime identity of installed packages).
//! * [`record`]: end-of-session assembly of every test's inputs from the capture's contexts.
//! * [`repro`]: `detpy repro` / `explore` decisions (search, ddmin, bundles, explore bookkeeping).
//! * [`reexec`]: `--det`'s re-exec decisions (personality, realpath, precompile stamps).
//! * [`backend`]: interception backends (Python hooks today, syscalls later).
//! * [`provable`]: the general rule: a test is IDENTICAL only when everything it did is accounted for.

pub mod backend;
pub mod cache;
pub mod cassette;
pub mod datachunks;
pub mod deps;
pub mod distfiles;
pub mod event;
pub mod node_session;
pub mod fingerprint;
pub mod host;
pub mod order;
pub mod proof;
pub mod provable;
pub mod record;
pub mod record_source;
pub mod recorder;
// rust-hotpaths-2: repro / reexec decisions
pub mod reexec;
pub mod repro;
pub mod schedule;
pub mod shared;
// block F build (B1): the strace dependency parser, shared by fenvix-go and fenvix-light
pub mod strace;
pub mod trace;
pub mod treehash;
pub mod verify;

pub use event::{Event, Source};
pub use fingerprint::{Fingerprinter, TestRecord};
pub use provable::{account, judge, Accounting, Attestation, Verdict};
pub use recorder::{Recorder, RecorderConfig};
