# Reference files (test only, never product code)

- `svcfp.py`, `fp2.sh`: copied unchanged from `fenvix-engine-cli` `claude/block-f` eff1c49ee,
  `harness/light_f/vendor/`. They are the prototype's database fingerprint. The test `db_fingerprint_port_equals_svcfp`
  runs them and the Rust port (`fenvix-light fingerprint`) on the same server and compares the `plain` and `canon`
  lines (plan component 9, T5).
