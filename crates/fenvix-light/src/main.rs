//! fenvix-light CLI.
//!
//! ```text
//! fenvix-light install  --job JOB.json [-- <install command...>]   lookup, restore or run, then record
//! fenvix-light dbsetup  --job JOB.json                              lookup, restore or run the setup steps
//! fenvix-light build    --job JOB.json                              after the job: the copies and their verdicts
//! fenvix-light status   --job JOB.json                              the per-job record (JSON)
//! fenvix-light stop     --job JOB.json                              stop the job's service
//! fenvix-light fingerprint --job JOB.json                           the service's canon fingerprint (svcfp port)
//! ```
//! `FENVIX_LIGHT=step1` turns step 1 on; unset or `off` is today's job, byte for byte.

use fenvix_light::job::Job;

fn usage() -> i32 {
    eprintln!("usage: fenvix-light <install|dbsetup|build|status|stop|fingerprint> --job JOB.json [-- command...]");
    2
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let code = run(&args);
    std::process::exit(code);
}

fn run(args: &[String]) -> i32 {
    if args.len() < 2 {
        return usage();
    }
    let sub = args[1].as_str();
    let mut job_path = None;
    let mut rest: Option<Vec<String>> = None;
    let mut i = 2;
    while i < args.len() {
        match args[i].as_str() {
            "--job" if i + 1 < args.len() => {
                job_path = Some(args[i + 1].clone());
                i += 2;
            }
            "--" => {
                rest = Some(args[i + 1..].to_vec());
                break;
            }
            _ => return usage(),
        }
    }
    let Some(jp) = job_path else { return usage() };
    let job = match Job::load(std::path::Path::new(&jp)) {
        Ok(j) => j,
        Err(e) => {
            eprintln!("fenvix-light: {e}");
            return 2;
        }
    };
    match sub {
        "install" => fenvix_light::install::cmd(&job, rest),
        "dbsetup" => fenvix_light::db::cmd_dbsetup(&job),
        "build" => fenvix_light::build::cmd(&job),
        "status" => fenvix_light::status::cmd(&job),
        "stop" => fenvix_light::db::cmd_stop(&job),
        "fingerprint" => fenvix_light::db::cmd_fingerprint(&job),
        _ => usage(),
    }
}
