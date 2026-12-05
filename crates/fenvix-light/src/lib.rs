//! fenvix-light: block F speed step 1, the install copy and the database copy at job start
//! (`main-eng-review-block-f-build-plan-20261205.md` with its "Patch after reviewer round 1"; card F-1 to F-11).
//!
//! Commands (`main.rs`): `install`, `dbsetup`, `build`, `status`, plus `stop` and `fingerprint` for the service.

pub mod build;
pub mod db;
pub mod fsx;
pub mod gate;
pub mod install;
pub mod job;
pub mod key;
pub mod lockfile;
pub mod md5;
pub mod status;
pub mod store;
pub mod trace;
pub mod util;
