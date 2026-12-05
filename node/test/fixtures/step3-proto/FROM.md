# The prototype's step-3 hooks (test reference only, never product code)

`vitest_config_f13.mjs` and `vn_f13_hook.mjs` are copied unchanged from new-brain `fixtures/f-step3-plan/` (the
coordinator's copies of fenvix-engine-cli `claude/block-f` 7fb741f85 `harness/light_f/`). `light-step3.test.js` runs
its fixtures against them with `S3_ARM=prototype`, to show which fixtures are red against the prototype (plan, "Must-fail
fixtures"). The default arm runs the engine's own step 3 (`detjs vitest --det` with `FENVIX_LIGHT=step1,step3`).
