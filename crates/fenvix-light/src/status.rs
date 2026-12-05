//! `fenvix-light status`: the per-job record (component 11) as one JSON, for the summary and the exam.

use crate::job::{step1_on, Job};
use serde_json::{json, Value};

pub fn cmd(job: &Job) -> i32 {
    let install = job.read_rec("install.json").unwrap_or(Value::Null);
    let db = job.read_rec("dbsetup.json").unwrap_or(Value::Null);
    let build = job.read_rec("build.json").unwrap_or(Value::Null);
    let mut summary = vec![];
    if let Some(s) = install["summary"].as_str() {
        summary.push(s.to_string());
    }
    if let Some(s) = db["summary"].as_str() {
        summary.push(s.to_string());
    }
    let v = json!({
        "light": if step1_on() { "step1" } else { "off" },
        "install": install,
        "dbsetup": db,
        "build": build,
        "summary": summary.join("; "),
    });
    if step1_on() {
        job.write_rec("status.json", &v);
    }
    println!("{}", serde_json::to_string_pretty(&v).unwrap());
    0
}
