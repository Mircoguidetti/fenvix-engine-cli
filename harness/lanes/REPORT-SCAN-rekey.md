# Provability scan: rekey (scan-b)

## Determinism probe

The coordinator ordered this on 2026-12-04: finding 8 of `main-eng-review-cap-work-list-20261204.md`, as replaced by Patch P.
- **App:** rekey 1/4, rekey at 7e6f856.
- **Proto:** claude/m0-lanes b3439cb (the "Cap probe harness" head), one run.
- **Measurement:** every number is MEASURED on this container (4 CPU, 16087 MiB) unless marked otherwise.

### Setup

- **Engine:** `harness/lanes/proto` at b3439cb1b, extracted with `git archive` into the scratch directory `/srv/pb34`. No file was changed.
  - Its `rekey/` folder is cmp-identical to claude/scan-b's (`diff -r`: no difference).
- **Run:** `/srv/pb34/rk-det.sh`, copied into `harness/lanes/scan-out/rekey-det/rk-det.sh`. Steps:
  1. `docker rm -f` of every container.
  2. `rekey/setup.sh 7e6f856148c568a9de8cbf56adc3532c179f7afc`. This container had no rekey checkout and no rekey services, so they were made fresh. All 9 steps passed (`setup-steps.txt`).
  3. `APP=rekey SERIAL2=1 CAPDUMP="F36 F2 F3 F4 F8" scan_app.sh 1/4 /srv/tri/rekey-det-1/run`.
  4. `classes.py probe /srv/tri/rekey-det-1/run/scan /srv/tri/rekey-det-1/run/scan.json`.
- **Settings, as ordered:**
  - **`SERIAL2=1`:** `plan.json` has `"serial2": true`, `serial2.txt` = 1, and lanes 1 and 2 each ran the full serial order, F0..F110 (111 files).
  - **The fresh side** is scan_app.sh's fresh-at-k phase: rec/f1..f110.
  - **FP_ITEMS at every reset hold:** run_lane_m.sh always writes `rfp-<key>.items` at the reset hold, with `n=`/`lv=` (FP_COUNTS) since b3439cb. 108 of the 110 cuts have all three item files: rec/1, rec/2 and rec/f<k>.
  - **`CAPDUMP` holds:** F36, plus the first 4 fingerprint-only cuts of shard 1's scan.json (`harness/lanes/scan/rekey/scan-1.json`): 2, 3, 4 and 8.
    - "Fingerprint-only" uses classes.py's own `fp_only` rule: not provable, the why starts with "service fingerprint", and it has no "did not reach", "unflushed" or "bytes since".
    - Every one of the 5 holds has 89 relation dumps in rec/1, rec/2 and rec/f<k>.
- **Baseline:** the p5 data in new-brain `fixtures/cap-work-list-probe/p5`, with `classify3.out` and M0's fixture 5.
- **Comparison side:** this run's serial at k, rec/1 (serial A), as classes.py does. Serial B is rec/2.
- **Machine:** the run had the machine alone, except for M0's read-only pgattr.py and pgwhy.py at `nice -n 19` for about 1 minute during its lanes phase (the yourtal cross-lane check). The classes do not depend on time. The per-file times, and so `longest`, are ESTIMATED upper bounds, as in REPORT-SCAN.md.

### The run

**Phases** (ms, `phases.txt`; serial wall 258577 ms):

| prep | pgcopy | store | index | prelude | lanes | verify | fresh | analysis | total |
|---|---|---|---|---|---|---|---|---|---|
| 6194 | 3936 | 28 | 6639 | 51438 | 1049701 | 47 | 713464 | 642129 | 2493037 |

**Sensor** (`sensor-stop.txt`): trace.out has 15330028 records, **lost-lines 0**, wait-status 0; trace-p.out has lost-lines 0.

**Lanes A and B against the configured serial** (results.json):

| Run | Tests | Passed | Failed | Skipped |
|---|---|---|---|---|
| serial A (rec/1) | 1036 | 1017 | 14 | 5 |
| serial B (rec/2) | 1036 | 1017 | 14 | 5 |
| the configured serial | 1036 | 1035 | 1 | 0 |

- Lanes A and B fail the same 14 tests.
- 13 of the 14 pass in the configured serial. They are in `test/analytics-cache.test.ts`, `test/ssrf-guard.test.ts` and `test/webhook-endpoint-isolation.test.ts`: lane reds of ours. The 14th is red in serial too.
- These reds do not enter the classes, which compare database items only.

**scan.json** (this run, rec/1 as the lane):
- S 1, 0 provable cuts, longest 598.7 s;
- "does not fit (S < 4); doors also present";
- door kinds: DNS (with the prelude door 8.8.4.4:53 and 8.8.8.8:53), Redis, loopback, unix socket, other.

### `classes.py probe`, in full

```
$ python3 harness/lanes/proto/classes.py probe /srv/tri/rekey-det-1/run/scan /srv/tri/rekey-det-1/run/scan.json
rekey_test api_keys noise cuts: F1:noise F5:noise F6:noise F11:noise F12:noise F13:noise F16:noise F19:noise F22:noise F23:noise F38:noise F39:noise F41:noise F45:noise F47:noise F53:noise F54:noise F55:noise F57:noise F60:noise F63:noise F64:noise F65:noise F68:noise F70:noise F71:noise F72:noise F75:noise F77:noise F79:noise F88:noise F91:noise
rekey_test application_grants noise cuts: F77:noise F88:noise
rekey_test application_roles noise cuts: F1:noise F5:noise F6:noise F11:noise F12:noise F13:noise F16:noise F17:noise F19:noise F22:noise F23:noise F27:noise F28:noise F30:noise F31:noise F35:noise F38:noise F39:noise F40:noise F41:noise F42:noise F45:noise F47:noise F53:noise F54:noise F55:noise F56:noise F57:noise F60:noise F63:noise F64:noise F65:noise F68:noise F70:noise F71:noise F72:noise F75:noise F77:noise F79:noise F88:noise F89:noise F91:noise F95:noise F103:noise
rekey_test applications noise cuts: F1:noise F5:noise F6:noise F11:noise F12:noise F13:noise F16:noise F17:noise F19:noise F22:noise F23:noise F27:noise F28:noise F30:noise F31:noise F35:noise F38:noise F39:noise F40:noise F41:noise F42:noise F45:noise F47:noise F53:noise F54:noise F55:noise F56:noise F57:noise F60:noise F63:noise F64:noise F65:noise F68:noise F70:noise F71:noise F72:noise F75:noise F77:noise F79:noise F88:noise F89:noise F91:noise F95:noise F103:noise
rekey_test billing_credentials noise cuts: F6:noise F11:noise F22:noise F27:noise F38:noise F41:noise F53:noise F63:noise F68:noise F72:noise F75:noise F79:noise F89:noise F91:noise
rekey_test billing_events noise cuts: F6:noise F11:noise F22:noise F27:noise F28:noise F38:noise F41:noise F53:noise F56:noise F63:noise F68:noise F72:noise F75:noise F79:noise F89:noise F91:noise
rekey_test coupon_amounts noise cuts: F63:noise
rekey_test coupons noise cuts: F63:noise
rekey_test email_logs noise cuts: F1:noise F5:noise F6:noise F7:noise F11:noise F12:noise F13:noise F16:noise F17:noise F19:noise F22:noise F27:noise F28:noise F30:noise F35:noise F38:noise F39:noise F40:noise F41:noise F45:noise F47:noise F53:noise F55:noise F56:noise F60:noise F63:noise F64:noise F68:noise F70:noise F72:noise F75:noise F77:noise F79:noise F88:noise F89:noise F91:noise F94:noise
rekey_test end_users noise cuts: F11:noise F19:noise F28:noise F38:noise F41:noise F53:noise F56:noise F60:noise F63:noise F64:noise F72:noise F75:noise F77:noise F79:noise F88:noise F91:noise
rekey_test organization_roles noise cuts: F1:noise F5:noise F6:noise F11:noise F12:noise F13:noise F16:noise F17:noise F19:noise F22:noise F23:noise F27:noise F28:noise F30:noise F31:noise F35:noise F38:noise F39:noise F40:noise F41:noise F42:noise F45:noise F47:noise F53:noise F54:noise F55:noise F56:noise F57:noise F60:noise F63:noise F64:noise F65:noise F68:noise F70:noise F71:noise F72:noise F75:noise F77:noise F79:noise F88:noise F89:noise F91:noise F95:noise F103:noise
rekey_test pg_class leftover cuts: F9:leftover F25:leftover F43:leftover F44:leftover F47:leftover F60:leftover F68:leftover F70:leftover F77:leftover F83:leftover F84:leftover F85:leftover F98:leftover F99:leftover F107:leftover F108:leftover F109:leftover F110:leftover
rekey_test plan_entitlements noise cuts: F95:noise
rekey_test plan_prices noise cuts: F6:noise F11:noise F27:noise F28:noise F38:noise F41:noise F53:noise F56:noise F63:noise F68:noise F72:noise F75:noise F79:noise F91:noise
rekey_test plans noise cuts: F6:noise F11:noise F27:noise F28:noise F38:noise F41:noise F53:noise F56:noise F63:noise F68:noise F72:noise F75:noise F79:noise F91:noise F95:noise
rekey_test refresh_tokens noise cuts: F11:noise F19:noise F28:noise F38:noise F41:noise F53:noise F60:noise F63:noise F64:noise F72:noise F75:noise F79:noise F91:noise
rekey_test security_events mixed cuts: F1:noise F2:mixed F3:mixed F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed F41:mixed F42:mixed F43:mixed F44:mixed F45:mixed F46:mixed F47:mixed F48:mixed F49:mixed F50:mixed F51:mixed F52:mixed F53:mixed F54:mixed F55:mixed F56:mixed F57:mixed F58:mixed F59:mixed F60:mixed F61:mixed F62:mixed F63:mixed F64:mixed F65:mixed F66:mixed F68:mixed F69:mixed F70:mixed F71:mixed F72:mixed F73:mixed F74:mixed F75:mixed F77:mixed F78:mixed F79:mixed F80:mixed F81:mixed F82:mixed F83:mixed F84:mixed F85:mixed F86:mixed F87:mixed F88:mixed F89:mixed F90:mixed F91:mixed F92:mixed F93:mixed F94:mixed F95:mixed F96:mixed F97:mixed F98:mixed F99:mixed F100:mixed F101:mixed F102:mixed F103:mixed F104:mixed F105:mixed F106:mixed F107:mixed F108:mixed F109:mixed F110:mixed
rekey_test signing_keys mixed cuts: F3:noise F4:mixed F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:noise F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed F41:mixed F42:mixed F43:mixed F44:mixed F45:mixed F46:mixed F47:mixed F48:mixed F49:mixed F50:mixed F51:mixed F52:mixed F53:mixed F54:mixed F55:mixed F56:mixed F57:mixed F58:mixed F59:mixed F60:mixed F61:mixed F62:mixed F63:mixed F64:mixed F65:mixed F66:mixed F68:mixed F69:mixed F70:mixed F71:mixed F72:mixed F73:mixed F74:mixed F75:mixed F77:mixed F78:mixed F79:mixed F80:mixed F81:mixed F82:mixed F83:mixed F84:mixed F85:mixed F86:mixed F87:mixed F88:mixed F89:mixed F90:mixed F91:mixed F92:mixed F93:noise F94:mixed F95:mixed F96:mixed F97:mixed F98:mixed F99:mixed F100:mixed F101:mixed F102:mixed F103:mixed F104:mixed F105:mixed F106:mixed F107:mixed F108:mixed F109:mixed F110:mixed
rekey_test subscriptions noise cuts: F91:noise
rekey_test support_capabilities noise cuts: F13:noise F16:noise
rekey_test tenant_email_verification_tokens noise cuts: F1:noise F5:noise F6:noise F7:noise F12:noise F13:noise F16:noise F17:noise F19:noise F22:noise F27:noise F28:noise F30:noise F35:noise F39:noise F40:noise F41:noise F45:noise F47:noise F53:noise F55:noise F56:noise F63:noise F68:noise F70:noise F72:noise F75:noise F77:noise F79:noise F88:noise F89:noise F91:noise F94:noise
rekey_test tenant_invitations noise cuts: F77:noise F88:noise
rekey_test tenant_mcp_refresh_tokens mixed cuts: F4:noise F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed F41:mixed F42:mixed F43:mixed F44:mixed F45:mixed F46:mixed F47:mixed F48:mixed F49:mixed F50:mixed F51:mixed F52:mixed F53:mixed F54:mixed F55:mixed F56:mixed F57:mixed F58:mixed F59:mixed F60:mixed F61:mixed F62:mixed F63:mixed F64:mixed F65:mixed F66:mixed F68:mixed F69:mixed F70:mixed F71:mixed F72:mixed F73:mixed F74:mixed F75:mixed F77:mixed F78:mixed F79:mixed F80:mixed F81:mixed F82:mixed F83:mixed F84:mixed F85:mixed F86:mixed F87:mixed F88:mixed F89:mixed F90:mixed F91:mixed F92:mixed F93:mixed F94:mixed F95:mixed F96:mixed F97:mixed F98:mixed F99:mixed F100:mixed F101:mixed F102:mixed F103:mixed F104:mixed F105:mixed F106:mixed F107:mixed F108:mixed F109:mixed F110:mixed
rekey_test tenant_memberships noise cuts: F1:noise F5:noise F6:noise F7:noise F12:noise F13:noise F16:noise F17:noise F19:noise F22:noise F27:noise F28:noise F30:noise F35:noise F39:noise F40:noise F41:noise F45:noise F47:noise F53:noise F55:noise F56:noise F63:noise F68:noise F70:noise F72:noise F75:noise F77:noise F79:noise F88:noise F89:noise F91:noise F94:noise
rekey_test tenant_oauth_auth_codes mixed cuts: F11:noise F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed F41:mixed F42:mixed F43:mixed F44:mixed F45:mixed F46:mixed F47:mixed F48:mixed F49:mixed F50:mixed F51:mixed F52:mixed F53:mixed F54:mixed F55:mixed F56:mixed F57:mixed F58:mixed F59:mixed F60:mixed F61:mixed F62:mixed F63:mixed F64:mixed F65:mixed F66:mixed F68:mixed F69:mixed F70:mixed F71:mixed F72:mixed F73:mixed F74:mixed F75:mixed F77:mixed F78:mixed F79:mixed F80:mixed F81:mixed F82:mixed F83:mixed F84:mixed F85:mixed F86:mixed F87:mixed F88:mixed F89:mixed F90:mixed F91:mixed F92:mixed F93:mixed F94:mixed F95:mixed F96:mixed F97:mixed F98:mixed F99:mixed F100:mixed F101:mixed F102:mixed F103:mixed F104:mixed F105:mixed F106:mixed F107:mixed F108:mixed F109:mixed F110:mixed
rekey_test tenant_oauth_clients mixed cuts: F4:noise F5:mixed F6:mixed F7:mixed F8:mixed F9:mixed F10:mixed F11:mixed F12:mixed F13:mixed F14:mixed F15:mixed F16:mixed F17:mixed F18:mixed F19:mixed F20:mixed F21:mixed F22:mixed F23:mixed F24:mixed F25:mixed F26:mixed F27:mixed F28:mixed F29:mixed F30:mixed F31:mixed F32:mixed F33:mixed F34:mixed F35:mixed F36:mixed F37:mixed F38:mixed F39:mixed F40:mixed F41:mixed F42:mixed F43:mixed F44:mixed F45:mixed F46:mixed F47:mixed F48:mixed F49:mixed F50:mixed F51:mixed F52:mixed F53:mixed F54:mixed F55:mixed F56:mixed F57:mixed F58:mixed F59:mixed F60:mixed F61:mixed F62:mixed F63:mixed F64:mixed F65:mixed F66:mixed F68:mixed F69:mixed F70:mixed F71:mixed F72:mixed F73:mixed F74:mixed F75:mixed F77:mixed F78:mixed F79:mixed F80:mixed F81:mixed F82:mixed F83:mixed F84:mixed F85:mixed F86:mixed F87:mixed F88:mixed F89:mixed F90:mixed F91:mixed F92:mixed F93:mixed F94:mixed F95:mixed F96:mixed F97:mixed F98:mixed F99:mixed F100:mixed F101:mixed F102:mixed F103:mixed F104:mixed F105:mixed F106:mixed F107:mixed F108:mixed F109:mixed F110:mixed
rekey_test tenant_refresh_tokens noise cuts: F1:noise F5:noise F6:noise F7:noise F12:noise F13:noise F16:noise F17:noise F19:noise F22:noise F27:noise F28:noise F30:noise F35:noise F39:noise F40:noise F41:noise F45:noise F47:noise F53:noise F55:noise F56:noise F63:noise F68:noise F70:noise F72:noise F75:noise F77:noise F79:noise F88:noise F89:noise F91:noise F94:noise
rekey_test tenant_users noise cuts: F1:noise F5:noise F6:noise F7:noise F12:noise F13:noise F16:noise F17:noise F19:noise F22:noise F27:noise F28:noise F30:noise F35:noise F39:noise F40:noise F41:noise F45:noise F47:noise F53:noise F55:noise F56:noise F63:noise F68:noise F70:noise F72:noise F75:noise F77:noise F79:noise F88:noise F89:noise F91:noise F94:noise
rekey_test tenants noise cuts: F1:noise F5:noise F6:noise F7:noise F11:noise F12:noise F13:noise F16:noise F17:noise F19:noise F22:noise F23:noise F27:noise F28:noise F30:noise F31:noise F35:noise F38:noise F39:noise F40:noise F41:noise F42:noise F45:noise F47:noise F53:noise F54:noise F55:noise F56:noise F57:noise F60:noise F63:noise F64:noise F65:noise F68:noise F70:noise F71:noise F72:noise F75:noise F77:noise F79:noise F88:noise F89:noise F91:noise F94:noise F95:noise F103:noise
rekey_test usage_meters noise cuts: F47:noise
rekey_test webauthn_challenges mixed cuts: F87:noise F88:mixed F89:mixed F90:mixed F91:mixed F92:mixed F93:mixed F94:mixed F95:mixed F96:mixed F97:mixed F98:mixed F99:mixed F100:mixed F101:mixed F102:mixed F103:mixed F104:mixed F105:mixed F106:mixed F107:mixed F108:mixed F109:mixed F110:mixed
rekey_test webhook_endpoints noise cuts: F13:noise F16:noise F27:noise F39:noise F45:noise
ub_fp_only with noise removed: provable cuts 0, S 1, longest 598.7 s
ub_fp_only with leftover or mixed removed: provable cuts 57, S 10, longest 89.5 s
```

(classes.err is empty.)

### Class per item per cut

The full per-cut classes are the `cuts:` lists above. Per item, counted over the 108 cuts:

| Item (rekey_test) | Class | Cuts where it differs | noise | leftover | mixed |
|---|---|---|---|---|---|
| api_keys | noise | 32 | 32 | 0 | 0 |
| application_grants | noise | 2 | 2 | 0 | 0 |
| application_roles | noise | 44 | 44 | 0 | 0 |
| applications | noise | 44 | 44 | 0 | 0 |
| billing_credentials | noise | 14 | 14 | 0 | 0 |
| billing_events | noise | 16 | 16 | 0 | 0 |
| coupon_amounts | noise | 1 | 1 | 0 | 0 |
| coupons | noise | 1 | 1 | 0 | 0 |
| email_logs | noise | 37 | 37 | 0 | 0 |
| end_users | noise | 16 | 16 | 0 | 0 |
| organization_roles | noise | 44 | 44 | 0 | 0 |
| pg_class | leftover | 18 | 0 | 18 | 0 |
| plan_entitlements | noise | 1 | 1 | 0 | 0 |
| plan_prices | noise | 14 | 14 | 0 | 0 |
| plans | noise | 15 | 15 | 0 | 0 |
| refresh_tokens | noise | 13 | 13 | 0 | 0 |
| security_events | mixed | 108 | 1 | 0 | 107 |
| signing_keys | mixed | 106 | 3 | 0 | 103 |
| subscriptions | noise | 1 | 1 | 0 | 0 |
| support_capabilities | noise | 2 | 2 | 0 | 0 |
| tenant_email_verification_tokens | noise | 33 | 33 | 0 | 0 |
| tenant_invitations | noise | 2 | 2 | 0 | 0 |
| tenant_mcp_refresh_tokens | mixed | 105 | 1 | 0 | 104 |
| tenant_memberships | noise | 33 | 33 | 0 | 0 |
| tenant_oauth_auth_codes | mixed | 98 | 1 | 0 | 97 |
| tenant_oauth_clients | mixed | 105 | 1 | 0 | 104 |
| tenant_refresh_tokens | noise | 33 | 33 | 0 | 0 |
| tenant_users | noise | 33 | 33 | 0 | 0 |
| tenants | noise | 46 | 46 | 0 | 0 |
| usage_meters | noise | 1 | 1 | 0 | 0 |
| webauthn_challenges | mixed | 24 | 1 | 0 | 23 |
| webhook_endpoints | noise | 5 | 5 | 0 | 0 |

- **Leftover or mixed (7 items):** security_events, signing_keys, tenant_mcp_refresh_tokens, tenant_oauth_auth_codes, tenant_oauth_clients, webauthn_challenges (all mixed); pg_class (leftover).
  - The 5 the p5 baseline named mixed are mixed here too, at 97 to 107 cuts each.
  - Each also has 1 to 3 noise-only cuts.
- **Noise (25 items):** the rest. They differ serial A against serial B, and their count and sequence measures are equal fresh against serial wherever they differ.

**Row dumps at F36 (CAPDUMP),** rows per relation:

| Relation | serial A | serial B | fresh | A = B (cmp) |
|---|---|---|---|---|
| signing_keys | 10 | 10 | 0 | no |
| security_events | 1749 | 1748 | 1 | no |
| tenant_oauth_clients | 25 | 25 | 0 | no |
| tenant_oauth_auth_codes | 23 | 23 | 0 | no |
| tenant_mcp_refresh_tokens | 27 | 27 | 0 | no |
| tenants | 0 | 0 | 0 | yes |

This is Probe Q's picture (P3): the tables hold rows in serial and are empty fresh.
- That is leftover state: the earlier files' rows are still there at the cut.
- The rows also differ between A and B, with the same counts. That part is noise: generated keys and timestamps.

### The 3 needs-count items, settled

On p5 these were needs-count: the hashes differ and there was no count to split them. This run's `n=` measures settle them. Values at three cuts, from rfp-F<k>.items (pg_class by its canonical `citem`, as classes.py and readset.differing use it):

| Item | Cut | serial A | serial B | fresh |
|---|---|---|---|---|
| _prisma_migrations | F9, F36, F50 | 4733ba7c… n=165 | the same | the same |
| pg_attribute | F9, F36, F50 | ea2fc093… n=6181 | the same | the same |
| pg_class (citem) | F9 | 277dc79e… | 277dc79e… | f6d39692… |
| pg_class (citem) | F36, F50 | 277dc79e… | 277dc79e… | 277dc79e… |

- **_prisma_migrations: no class.** It never differs at any of the 108 cuts, serial against serial or fresh against serial (n=165 everywhere).
- **pg_attribute: no class.** Same: it never differs (n=6181).
- **pg_class: leftover,** at 18 cuts: F9, F25, F43, F44, F47, F60, F68, F70, F77, F83, F84, F85, F98, F99, F107, F108, F109, F110.
  - Its canonical item is equal serial A against serial B at every cut, and differs fresh against serial at those 18.
  - Its raw `item` hash does differ A against B (for example F50), but classes.py and the boundary judge the canonical one.

### S under ub_fp_only with each class removed

classes.py's own `outcome`, through `scan.largest`, on this run's scan.json:

| Removed | Provable cuts | S | Longest |
|---|---|---|---|
| noise | 0 | **1** | 598.7 s |
| leftover or mixed | 57 | **10** | 89.5 s |

The longest times are ESTIMATED (see Machine).

### Outcome (fixed in advance; reported, not acted on)

**Leftover or mixed.** Removing them unlocks S 10. Removing noise unlocks nothing: all 57 fingerprint-only cuts name security_events or signing_keys (both mixed). Checked on scan.json.

By the rule fixed in Patch P step 5, **rekey 1/4's method is a' plus e1, with the cache-order question to `/plan-ceo-review` first.** Freezing at the source is not chosen for rekey. Nothing was acted on: no proof code was changed, and no item was masked.

### Saved outputs

`harness/lanes/scan-out/rekey-det/`:
- the result: classes.txt, scan.json, phases.txt;
- the run's records: scan_app.txt, setup-steps.txt, sensor-stop.txt, serial2.txt, plan.json;
- the script: rk-det.sh.

The run is at `/srv/tri/rekey-det-1`, local to this container: records, item files, row dumps and traces.

## Determinism counterfactuals (scan-b, 2026-12-05)

The coordinator's order (02:52): an offline computation on rekey 1/4's determinism run (section "Determinism probe" above), run between two exam suites (after lerna-lite, before ironcurtain), under `nice -n 19`.

**Method.**
- **Inputs:** the run `/srv/tri/rekey-det-1/run/scan` and its `scan.json`. The proto is b3439cb, at `/srv/pb34`.
- **Script:** `scan-out/rekey-det/counterfactuals.py`, output `counterfactuals.txt`.
- **What it reuses:** classes.py's own `probe_mode` and `combine`, imported unchanged, with `classes.outcome` itself for its two fixed sets.
- **What it adds:** for the 4 removal sets asked, outcome's loop body with the removed set as a parameter. `fp_only` and the per-cut test are copied verbatim, and `scan.largest` is called as `outcome` calls it.
- **Quoting:** each set is computed twice, with the item names as classes.py has them and with double quotes removed (scan-c 43ee2181b, outcome_unquoted.py).

**Result, MEASURED** (ub_fp_only upper bound, 110 cuts, 57 of which fail on the fingerprint only):

| Removed | Provable cuts | S | Longest slice (s) |
|---|---|---|---|
| nothing (the run) | 0 | 1 | 598.7 |
| 1. leftover only (a' alone) | 0 | 1 | 598.7 |
| 2. leftover and mixed | 57 | 10 | 89.5 |
| 3. noise and mixed | 44 | 9 | 92.6 |
| 4. everything (noise, leftover, mixed) | 57 | 10 | 89.5 |
| classes.outcome: noise | 0 | 1 | 598.7 |
| classes.outcome: leftover or mixed | 57 | 10 | 89.5 |

- **Removing leftover alone unlocks nothing.** The one leftover item is pg_class, and every fingerprint-only cut also names a mixed item: security_events, signing_keys, tenant_mcp_refresh_tokens, tenant_oauth_auth_codes, tenant_oauth_clients or webauthn_challenges. These are classed mixed at nearly every cut from F2 to F110.
- **Mixed decides.** Every set that removes mixed reaches S 9 or 10. Noise and mixed together give 44 cuts and S 9: the cuts that also name pg_class (leftover) stay unproven.
- **Quoting does not change rekey's result.** None of the 32 classed items has a double quote in its name; rekey's tables are snake_case. The unquoted runs print the same numbers: S 1 with noise removed, S 10 with leftover or mixed removed, as in "Determinism probe".

## Noise sources (scan-b, 2026-12-05)

The coordinator's read (03:00), run in the same gap under `nice -n 19`, read-only.

**Method.** The saved CAPDUMP rows of rekey 1/4's determinism run, serial A (`rec/1`) against serial B (`rec/2`), at the dumped holds F2, F3, F4, F8 and F36.
- **Scripts:** scan-c's noise.py and catpg.sh, verbatim from claude/scan-c `harness/lanes/REPORT-SCAN-unitae.md` "Noise sources" (`scan-out/rekey-det/noise.py`, `catpg.sh`). They were run with `NCLASS=mixed,noise CATUSER=rekey` and rekey's `prisma/schema.prisma`; output `noise.json`.
- **Catalog:** a throwaway server from a copy of the engine's job-start pgcopy `/srv/s0/pg` (Postgres 16; the copy's mtime matches the run's `pgcopy.txt`), on 127.0.0.1:25499, stopped afterwards. The source was not touched.
- **One difference from scan-c's run:** that copy predates the app's set-up, and its `rekey_test` has no tables. So the app's own migrations were applied to the throwaway `rekey_test` first (`prisma migrate deploy --schema prisma/schema.prisma`, as `apps/api/test/global-setup.ts` does; 89 tables, 2 user triggers).
- **Prisma annotations:** noise.py looks them up by table name, and rekey's models are mapped (`@@map("security_events")`), so they were read by hand from schema.prisma.

**What the dumps cover.**
- Only **mixed** relations differ A against B at the dumped holds. The 25 **noise**-class relations (api_keys, tenants, …) are noise at other cuts (F1, F5, F6, …), not at F2, F3, F4, F8 or F36, so their sources are **not measured** here.
- **Rows** (wc -l, MEASURED): equal A against B at F2, F3 and F4. At F8, security_events 667/667 and signing_keys 10/10 (the other tables' F8 counts were not compared).

**Result, MEASURED: 34 differing columns in 5 mixed relations.**

| Source | Columns | How told | Examples (A / B) |
|---|---|---|---|
| **db**: column default `CURRENT_TIMESTAMP` (Prisma `@default(now())`) | **4** | pg_attrdef | security_events.created_at (`2026-12-04 23:55:34.669` / `…34.606`); tenant_mcp_refresh_tokens.created_at (`23:56:12.084` / `23:56:11.95`); tenant_oauth_auth_codes.created_at (`23:58:49.646` / `23:58:48.753`); also tenant_oauth_clients.created_at |
| **app**: Prisma client-side `@default(cuid())` | **5** | no database default; schema.prisma `@id @default(cuid())` | security_events.id (`cmx9n60lp000r7dcumgz2ka4n` / `cmx9n60jy000r7dclt75gbzo4`); tenant_mcp_refresh_tokens.id; tenant_oauth_auth_codes.id; also tenant_oauth_clients.id, signing_keys.id |
| **app**: values derived from those cuids (foreign keys, and ids inside JSON) | **12** | no database default; they hold another row's cuid | security_events.tenant_id (`cmx9n5xlv00007dcu4zrnw1tn` / `cmx9n5xgl00007dclv53s1cwu`); security_events.metadata (`{"apiKeyId": "cmx9n66it000o7dib…"}` / `"cmx9n66p8000o7di6…"`); tenant_mcp_refresh_tokens.client_id; also application_id, actor_id and subject_end_user_id (security_events), tenant_user_id, tenant_id and replaced_by_id (tenant_mcp_refresh_tokens), client_id, tenant_user_id and tenant_id (tenant_oauth_auth_codes) |
| **app**: random input (crypto) | **5** | no database default; hashes of random tokens, a PKCE challenge, a generated key pair | tenant_mcp_refresh_tokens.token_hash (`1fc26370…` / `063b866d…`); tenant_oauth_auth_codes.code_challenge (`FP7ZrL0O…` / `-tzf6odR…`); signing_keys.kid (`X8RhFGeu…` / `8JQ6LRPk…`); also code_hash, private_pem_ciphertext |
| **app**: JS Date | **4** | no database default; set by the app from `new Date()` arithmetic | tenant_mcp_refresh_tokens.expires_at (`2026-12-05 00:56:12.083` / `00:56:11.949`); tenant_oauth_auth_codes.consumed_at (`23:58:49.653` / `23:58:48.76`); tenant_mcp_refresh_tokens.revoked_at (`23:56:12.102` / `23:56:11.968`); also tenant_oauth_auth_codes.expires_at |
| **unknown**: a row in A only | **4** (1 row) | security_events at F36: one event in A whose values do not occur in B (type `end_user.support_updated`, actor_type `operator`, ip loopback, user_agent the in-process test client) | columns type, actor_type, ip, user_agent. My reading: an event that one serial run records and the other does not, or records with other values; not resolved further |

- **Totals: db 4, app 26 (cuid 5 + derived 12 + random 5 + JS Date 4), unknown 4.** No differing column is set by a trigger (noise.py's trigger checks found none for these columns).
- **signing_keys is approximate.** Its public key column holds a multi-line PEM, which the line-based dump splits across lines: 8 of A's 10 lines parse to 1 field. So its columns are read by hand: id (cuid), kid and the private key ciphertext (a generated key pair: random input); created_at is not separable in this dump.

**The JS clock: rekey's tests do not freeze it suite-wide** (read in rekey's `apps/api`).
- `vitest.config.ts` has `setupFiles: ['./test/setup.ts']` and `globalSetup: ['./test/global-setup.ts']`; neither calls `vi.useFakeTimers` or `setSystemTime`.
- 8 of the 444 test files call `vi.useFakeTimers`, 6 of them with `toFake: ['Date']` (e.g. `mfa-replay.test.ts:47`, `session-stamp-same-instant.test.ts:44`, `sign-in-lockout.test.ts:253`), each within its own tests.
- Unitae, by contrast, freezes Date for its fixtures (`vi.useFakeTimers({ toFake: ['Date'], now: REFERENCE_NOW })`).
- **So rekey's time noise comes from both clocks:** Postgres's `CURRENT_TIMESTAMP` (4 columns) and the live JS clock (4 columns). The larger share is random: Prisma's client-side cuids, the values derived from them, and crypto-random tokens and keys (22 columns).

## PZ1 detjs in the lane (scan-b, 2026-12-05)

The coordinator's order (03:50, amended 03:54 and 04:09): rekey 1/4 with `SERIAL2=1`, on the lanes harness b3439cb, with the job's test command under detjs d551a00c. It is a prototype, not an exam run, and nothing else ran on the machine during it.

**Result: stopped at check (a). detjs and the harness's reset-hold hook conflict: both lanes hang at the F0 reset hold.**

**Run.**
- `/srv/pz1/pz1.sh` (copied to `scan-out/rekey-pz1/pz1.sh`), into `/srv/tri/rekey-pz1-1`, started 03:56:13 UTC. It is rk-det.sh with two changes: the scratch harness `/srv/pz1`, and CAPDUMP `F36 F2 F3 F4 F8` plus `F9:security_events` … `F35:security_events`.
- **Harness: b3439cb** (`/srv/pb34` copied to `/srv/pz1`). Only `rekey/testenv.sh` `testcmd` is changed (copied to `scan-out/rekey-pz1/testenv.sh`):
  `env FENVIX_HOME=/root/exam/fenvix-home /root/exam/fenvix-home/bin/fenvix-run node --project . --runner vitest --out $(dirname <json>)/fenvix-out --cache $(mktemp -d /tmp/fxc.XXXXXX) -- run --shard=1/4 --reporter=default --reporter=json --outputFile.json=<json> --det --det-epoch=2025-01-01T00:00:00Z --det-disable=order,isolation,net,fs --det-workers=1`
- **The change, by name:**
  - The coordinator's detjs flags go after `--`, where `fenvix-run node` passes runner arguments on to detjs. `--det` is detjs's own switch; `fenvix-run` has none.
  - `--det-workers=1`: rekey runs as one fork by its config file, which detjs's lane default does not read, so detjs would otherwise run several files at once across the harness's per-file holds.
  - A fresh empty `--cache` per invocation, so nothing can be reused.
  - `--out` next to the json report.
  - `FENVIX_JOB_SERVICES` is not set (declared services would put detjs on the real clock).
- **The epoch is in effect:** `epoch_ns` 1735689600000000000 = 2025-01-01T00:00:00Z (serial `fenvix-out/summary.json`).
- **The first start (03:54) used detjs's defaults.** It was stopped at its serial step, as the amendment ordered, and its numbers do not count (`/srv/tri/rekey-pz1-void-defaults`).

**What ran** (MEASURED, boot 2a361110, 4 CPU, 16087 MiB):

| Phase | ms |
|---|---|
| prep | 5539 |
| pgcopy | 2002 |
| store | 27 |
| index | 14040 |
| prelude | 52888 |

- **The configured serial reference** (`run/serial`, under detjs) completed: exit 1, wall 358724 ms (the saved det run's serial: 258577 ms).
- **The pre hold, on the main's ack FIFO, worked.**
- **Lanes 1 and 2** (lane mode, SERIAL2) each reached the reset hold of their first file, F0 (`test/access-control.test.ts`):
  - Their `holdtimes` record `rarr F0` at …451 and `rack F0` at …455 (ns), i.e. the harness acked F0 at 04:04:15.
  - Each wrote `rfp-F0.items`.
  - Then nothing more: no new hold for 301 s (stall watch), both consoles unchanged since 04:04:09, 0 % CPU.
- Stopped at 04:10, as the order says; no workaround. No OOM: node peak RSS 438312 kB (VmRSS, sampled every 10 s).

**The conflict, MEASURED** (process state, then the code that explains it):
- **The worker** (`node (vitest 1)`, pid 22949; the same in lane 2, pid 22950): main thread in `wait_for_partner`, syscall 257 `openat(AT_FDCWD, "/run/fenvix/rack", O_RDONLY|O_CLOEXEC)`. It is opening the reset-hold ack FIFO again.
- **The harness** (`run_lane_m.sh` 1 / 2, pids 21625 / 21626): `openat("/lanes/<n>/ctl/hold", O_RDONLY)`, waiting for the worker's next hold.
- **Mechanism:**
  - The harness's reset hook (`patch_vitest.py` RHOLD, in `@vitest/runner`) writes `R F0` to `/run/fenvix/hold` and then reads `/run/fenvix/rack` with `fs.openSync(p, 'r')`.
  - Under detjs's cache capture, `fs.openSync` with a read flag first records the path as an input: `cache/capture.js` `open('r')` → `cap.read(path, 'f')` → `dep('f', abs)` → `native.fileDigest(abs)`, which **reads the file to hash it, before the real open**.
  - On a FIFO, that digest read consumes the harness's `ok`. The real `openSync` then waits for a writer that has already written and gone.
  - The same holds for any FIFO a test process opens for reading. It does not depend on `--det-disable`: `fs` is disabled, but cache capture is on, because `fenvix-run` passes `--det-cache`.
- **The first failure line:** there is no failure line, the run hangs. The last lines are the worker blocked in `openat("/run/fenvix/rack")`, and `rack F0` in `holdtimes` with no `rarr F1`.
- **Check (a): FAIL.** `serial2.txt` was never written, and `rfp-F<k>.items` reached only F0 in rec/1 and rec/2 (saved det run: 108 of 110 cuts). So (b), (c), (d) and the noise columns were not measured.

**What the serial reference shows about detjs here** (its own output, MEASURED; not part of the checks above):

| | detjs serial (PZ1) | saved det run serial |
|---|---|---|
| Tests | 1036 | 1036 |
| Failed | **15** | 1 (`ssrf-guard`, DNS, red serially) |
| NOT PROVEN | all 1036 (guard: `native service client: prisma library engine`, Postgres undeclared) | – |

- **14 reds appear under detjs only.** `fenvix-run`'s single-test rerun found 1 flaky (`auth-lifecycle-outbox` "a password change whose event cannot be written keeps the old password" passes alone); 13 stayed red. First lines:
  - `support-cases.test.ts` (3), `support-cases-surfaces.test.ts`: `expected 1735689600008 to be greater than 1796443217965`. A JS-side stamp on the 2025-01-01 virtual epoch against a Postgres `now()` stamp of the real 2026-12-05. **The two clocks disagree.**
  - `app-stats.test.ts`: `expected +0 to be 2` (a 30-day window). `custom-email-topics-and-recipients.test.ts`: `expected 3 to be +0` (a time filter). `usage-idempotency.test.ts` (2): `expected 201 to be 402`, `expected 400 to be 201` (billing month).
  - `end-user-ban.test.ts`, `unverified-operator-claim.test.ts`: `MFA_CHALLENGE_INVALID … invalid or expired` (expiry across the two clocks).
  - `operator-account-enumeration.test.ts`: `expected 0.001 to be greater than 0.01` (measured duration on the virtual clock).
  - `checkout-provider-binding.test.ts`: `Cannot read properties of undefined (reading 'accessToken')`.
  - `auth-lifecycle-outbox.test.ts`, `support-cases.test.ts` "secret key …": `Test timed out in 15000ms`.
  - These are engine-only reds of ours (a virtual JS clock against a live database clock). They are routed, not fixed.
- **One more wrapper conflict:** `fenvix-run`'s failure reruns ("once more, alone") pass the job's `--outputFile.json` again, so the job's `results.json` ends as the last rerun's (1 file, 8 tests). The run's outcomes are in `fenvix-out/outcomes.json` (1021 passed, 15 failed). Inside the harness, the lanes' `results.json` would be overwritten the same way.

**Also asked, not measured because of the stop:** the per-column detjs `random`/`time` events (c.1), and the first hold where serial A's extra security_events row appears (c.2). The latter does not need detjs; it can come from the cross-run probe's `F9`-`F35` dumps if they are added there (not ordered for I4, so not added).

## Cross-run noise (scan-b, 2026-12-05)

The coordinator's order (I4, 03:54 and 04:12): a second plain rekey 1/4 `SERIAL2=1` run (no detjs) on the same harness b3439cb, compared with the saved det run (`/srv/tri/rekey-det-1`, "Determinism probe") at every k. Add `F9:security_events` … `F35:security_events` CAPDUMP holds to find where the serial A/B row difference first appears. Nothing else ran on the machine.

**Run.**
- `/srv/pb34/xrun.sh` (copied to `scan-out/rekey-det-2/xrun.sh`): rk-det.sh with a new OUT `/srv/tri/rekey-det-2`, and CAPDUMP `F36 F2 F3 F4 F8` plus the 27 security_events holds. Started 04:19:56, done 05:01:57 UTC.
- The machine is the same container (boot 2a361110). Before the run, rekey's setup recreated its services (`docker rm -f`, then setup.sh at 7e6f856), exactly as the saved run did.
- An earlier start at 04:11 was stopped in its set-up, for the ironcurtain re-qualify (coordinator 04:11); it is kept as `/srv/tri/rekey-det-2-stopped`.

**Run figures** (MEASURED):

| | This run | Saved det run |
|---|---|---|
| Phases (ms) | prep 6201, pgcopy 1904, store 32, index 25972, prelude 42476, **lanes 1030408**, verify 54, fresh 732695, analysis 355562, total 2195405 | lanes 1049701 |
| `rec/serial2.txt` | 1 | 1 |
| `rfp-F<k>.items` in rec/1 and rec/2 | 109 each | 109 each |
| fresh-at-k directories | 110 | 110 |

- **The hold protocol behaves the same in both runs.**
- **Classes** (`classes.py probe`): the same 32 items with the same class, except `email_logs`, which is **noise** in the saved run and **mixed** here.
- **S under ub_fp_only:** noise removed gives 1 provable cut, S 1, longest 585.6 s (saved: 0, S 1, 598.7 s). Leftover or mixed removed gives 57 cuts, S 10, longest 87.2 s (saved: 57, S 10, 89.5 s). Same outcome.

**rec/1 against rec/1, every k** (`classes.load` on both runs' `rec/1/rfp-F<k>.items`, k = 0…110; 109 holds compared; `scan-out/rekey-det-2/xrun.txt`). **45 items differ across the two runs:**

| Group | Items | Differs across runs | Differs A against B within the saved run |
|---|---|---|---|
| **Catalog of rekey_test** | pg_class, pg_attribute, pg_depend, pg_index, pg_constraint, pg_type, pg_proc, pg_trigger, pg_attrdef, pg_enum, pg_sequence (11) | at **all 109** holds, row counts equal (e.g. pg_attribute n=6181, pg_depend 4165, pg_proc 3300) | **never** |
| **Shared catalog, from database rekey** | pg_database (n=5), pg_authid (n=15) | all 109, counts equal | never |
| **`_prisma_migrations`** | (n=165) | all 109, count equal | never |
| **App tables** | security_events, signing_keys, tenant_mcp_refresh_tokens, tenant_oauth_clients, tenant_oauth_auth_codes, webauthn_challenges, tenants, applications, application_roles, organization_roles, api_keys, email_logs, tenant_users, tenant_memberships, tenant_refresh_tokens, tenant_email_verification_tokens, billing_events, billing_credentials, plans, plan_prices, end_users, refresh_tokens, webhook_endpoints, support_capabilities, tenant_invitations, application_grants, usage_meters, coupons, coupon_amounts, subscriptions, plan_entitlements (31) | at 1 to 108 holds | **at exactly the same number of holds** (e.g. security_events 108/108, signing_keys 106/106, tenants 47/47), counts equal |

- **Cross-run-only items** (catalog, pg_database, pg_authid, `_prisma_migrations`): 16 items, same counts, different values. Every run recreates the Postgres container and the test database and re-applies the migrations, so OIDs, the migration rows' ids and timestamps, and the roles' stored values are new. My reading: the hashes do not say which column; not resolved further.
  - They never differ within a run (A against B, same container). So a seed taken from the previous run's serial state (a') would carry all 16 as cross-run noise, unless the fingerprint leaves them out.
- **The app tables' noise is the same across runs as within a run:** at every k where serial A of one run differs from serial A of the other, A and B of the saved run differ too, and nowhere else.

**Serial A's extra security_events row (c.2)** (CAPDUMP rows, this run's rec/1 against rec/2; the saved run has dumps only at F2, F3, F4, F8 and F36, as said in "Noise sources"):

| Hold | Rows A / B |
|---|---|
| F2 … F16 | equal (F16: 1058 / 1058) |
| **F17** | **1142 / 1144** (first difference) |
| F18 | 1197 / 1199 |
| F36 | 1747 / 1749 |
| saved run F36 | 1749 / 1748 |

- **The extra rows:** grouped by (actor_type, type), B has 2 more `(operator, end_user.support_updated)` rows from F17 on. In the saved run, A had 1 more of the same.
- **The file:** the difference first shows between holds F16 and F17, so it is written by **F16 = `test/support-cases.test.ts`** (keys.json; F17 is `test/entitlement-overrides.test.ts`).
- **Per subject** (operator `support_updated` events per end user, sorted):
  - This run: A [4, 2, 1, 1, 1], B [6, 2, 1, 1, 1].
  - Saved run: A [6, 2, 1, 1, 1], B [5, 2, 1, 1, 1].
  - Only one user's count moves. Which user it is was not resolved by name; the reading below rests on the code.
- **Mechanism: neither clock-driven nor random-driven; it depends on the order of concurrent requests.** Read in rekey 7e6f856:
  - `support-cases.test.ts:335` "eight changes racing eight first sign-ins on new devices do not deadlock" sends 8 concurrent `PATCH`es with alternating capabilities (`i % 2 === 0 ? 'beta-builds' : 'log_export'`), together with 8 sign-ins.
  - Each PATCH locks the open case (`lockOpenCase`, `SELECT … FOR UPDATE`), and only a PATCH that changes the case writes an event (`changeCaseIn` → `recordSupportEvent(tx, 'end_user.support_updated', …)`; test line 181: "a PATCH that changes nothing writes nothing").
  - So the event count is the number of value changes in the order the 8 PATCHes take the lock, between 1 and 8.
  - A virtual clock or seeded random values would not fix it. It is scheduling noise, and it stays noise.

## Bound with scheduling noise (scan-b, 2026-12-05)

The coordinator's order (05:03): one recompute on saved data only, for both rekey 1/4 determinism runs: det-1 (`/srv/tri/rekey-det-1`, "Determinism probe") and det-2 (`/srv/tri/rekey-det-2`, "Cross-run noise"). No new run.

**Method:** `scan-out/rekey-det/bound.py`, output `bound.txt`.
- It uses classes.py's `probe_mode` and `combine` (imported unchanged) for each run's own item classes, and classes.outcome's per-cut test (`fp_only` verbatim). Under `ub_fp_only`, a fingerprint-only cut is provable when every item it names (scan.json `differing`) is removable; then `scan.largest`.
- **Counterfactual 1:** every classed item is removable. Leftover and mixed stand in for b (writer replay within one run); noise stands in for the DB-clock and JS-Date columns at the upper bound of a column read-set. **Except `security_events` at every cut k ≥ 17:** scheduling noise from `support-cases.test.ts:335` ("Cross-run noise").
- **Counterfactual 2:** as 1, and also kept failing: every item whose serial A/B difference is not resolved to a clock or random column.
  - **Resolved, from the CAPDUMP rows** ("Noise sources", noise.json): security_events, signing_keys, tenant_mcp_refresh_tokens, tenant_oauth_auth_codes, tenant_oauth_clients. All their differing columns are db clock, app cuid, derived ids, crypto random or JS Date, apart from security_events' one A-only row, which is the F16 scheduling noise.
  - **Not resolved** (no dump of their differing rows; the same 26 in both runs): api_keys, application_grants, application_roles, applications, billing_credentials, billing_events, coupon_amounts, coupons, email_logs, end_users, organization_roles, plan_entitlements, plan_prices, plans, refresh_tokens, subscriptions, support_capabilities, tenant_email_verification_tokens, tenant_invitations, tenant_memberships, tenant_refresh_tokens, tenant_users, tenants, usage_meters, webauthn_challenges, webhook_endpoints.
  - pg_class (leftover) is removed by b in both counterfactuals.

**Result, MEASURED** (110 cuts per run):

| Run | Counterfactual | Provable cuts | S | Longest slice (s) | Provable cuts |
|---|---|---|---|---|---|
| det-1 | 1 | 8 | 2 | 419.5 | 2, 3, 4, 8, 9, 10, 14, 15 |
| det-1 | 2 | 8 | 2 | 419.5 | same |
| det-2 | 1 | 9 | 2 | 404.0 | 2, 3, 4, 8, 9, 10, 14, 15, and **106** |
| det-2 | 2 | 9 | 2 | 404.0 | same |
| det-1 / det-2, for comparison | everything removed, no scheduling noise ("Determinism counterfactuals") | 57 | 10 | 89.5 | – |

- **security_events closes every fingerprint-only cut from F17 on.** It is named by 108 of the 110 cuts in each run, 92 of them at k ≥ 17. So all the counterfactual's provable cuts lie in F2…F15: 8 cuts, S 2 (down from S 10).
- **Counterfactual 2 changes nothing.** The 26 unresolved items are named only at cuts that fail anyway: either on "service bytes since the file start" (1, 5, 6, 7, 11, 12, 13 and 16 among k ≤ 16; not fingerprint-only, so outside `ub_fp_only`), or at k ≥ 17. The fingerprint-only cuts at k ≤ 16 name only pg_class and the 5 resolved relations.
- **det-2's cut 106 is not from the counterfactual.** scan.json holds it already: "held by the read-set rule", because the slice that starts at F106 (`test/operator-oauth-rekey-provider.test.ts`) reads or writes none of its differing relations. In det-1 the same cut fails on the read-set ("relation public.security_events differs and slice 2 read or wro…"), so it holds in one run of two. Without it det-2 is the same as det-1 (8 cuts, S 2).

**The last file whose cut can still be provable once F16 has run:** in `ub_fp_only`, none after F16 (`support-cases.test.ts`). The last provable cut is the one at F15 (`test/operator-mcp-write-tier-escalation.test.ts`); cut 16 fails on service bytes, and every cut from F17 names security_events. Past F16, only the read-set rule can still hold a cut, as F106 (`operator-oauth-rekey-provider.test.ts`) did in det-2 but not in det-1.

## RL1 row-level read-set (scan-b, 2026-12-05)

The coordinator's order (05:05): probe RL1 (e1), a prototype, not an exam run. Do the files after F16 read F16's `security_events` rows at all? Nothing else ran on the machine.

**Run.**
- `/srv/rl1/rl1.sh` (copied to `scan-out/rekey-rl1/rl1.sh`): rekey 1/4 `SERIAL2=1` on a scratch copy of b3439cb (`/srv/rl1`), into `/srv/tri/rekey-rl1-1`. Started 05:06:12, done 05:50 UTC. Boot 2a361110.
- **The one change, by name** (`run_lane_m.sh` line 81, copied to `scan-out/rekey-rl1/run_lane_m.sh`): every lane-side Postgres starts with `-c log_statement=all -c log_line_prefix=%m_[%p]_ -c log_parameter_max_length=-1`. Before, it was `log_statement=all` with that prefix, only for Probe Q's lane mode.
- CAPDUMP: `security_events` at F16, F17, F36, F60, F90 and F110.

**Run figures** (MEASURED):

| Phase | ms |
|---|---|
| prep | 5543 |
| pgcopy | 1768 |
| store | 26 |
| index | 27408 |
| prelude | 44028 |
| lanes | 1002852 |
| verify | 47 |
| fresh | 704647 |
| analysis | 547870 |
| total | 2353414 |

- `rec/serial2.txt` 1; 109 `rfp-F<k>.items` in rec/1 and in rec/2.
- Statement logs: 71.6 MB per serial side (`rec/1/pg.log`, `rec/2/pg.log`).
- Classes: noise removed gives S 1; leftover or mixed removed gives 59 cuts, S 10 (`classes.txt`).
- **Disk:** the root volume filled during the fresh and analysis phases. To keep the run alive I removed my own scratch copies that can be recreated: `/srv/ic-repro`'s node_modules, the `/srv/eng-d551` worktree (d551a00c stays installed), `/srv/pz1`, `/srv/m0t`, `/srv/xl`, and two byte-identical copies of recorded runs in `/srv/e3b`, whose originals are kept in `/srv/tri`. The analysis logs show no ENOSPC, and the run completed.

**Method** (`scan-out/rekey-rl1/rl1.py`; outputs `rl1-side<A|B>-W<writer>.txt/.json`):
- **Statements:** every `statement:` and `execute …:` line of the lane log, with its `DETAIL: parameters`.
- **File windows:** from `holdtimes`. File k runs from the `ack` of the previous main hold to `arr Fk`.
- **The writer's owners:** tenant_id, application_id, actor_id and subject_end_user_id of every `security_events` INSERT in its window.
- **Classification of a later statement on `security_events`:**
  - **CLEARED** only by a WHERE without OR that holds an equality or IN on an owner column whose bound values are all outside the writer's owners.
  - **A plain `INSERT … VALUES`** reads no row and is counted apart.
  - **Everything else READS:** no WHERE, OR, an unresolved join, no owner equality.
  - The harness's own fingerprint queries (`string_agg`) are left out.

**1. The differing rows at F17** (CAPDUMP, A against B):

| Hold | security_events rows A / B |
|---|---|
| F16 | 1058 / 1066 |
| F17 | 1144 / 1152 |
| F36 | 1749 / 1757 |
| F110 | 2736 / 2744 |

- **This run's difference is not F16's.**
  - F16's own rows are equal on both sides: between holds F16 and F17 each side gains 86 rows, all owned by F16's tenants and applications (16 tenants, 16 apps), with the same counts by (actor_type, type).
  - The 8 rows that differ are B's extra `(operator, app.auth_config_updated)` events: 12 in B against 4 in A with ip `10.95.18.1`, the lane's mirrored interface. PKs e.g. `cmx9yllgg00d17ds0rqtaztvw`, `cmx9ylljj00dk7ds0tr1vs5vf`, `cmx9yllk400dl7ds0gpevtcpf`.
  - **Owner:** all of them belong to one tenant and one application, both F9's.
  - **Written by F9 = `test/email-send-control.test.ts`**, in the window of file 9.
- **Mechanism (rekey 7e6f856):** `email-send-control.test.ts:679-743` runs ROUNDS of concurrent `PATCH …/auth-config` requests and accepts `[200, 409]`; each 200 records an event. So the count depends on how the race resolves: scheduling noise of the same kind as F16's (`support-cases.test.ts:335`), which in this run happened to resolve the same way on both sides.
- So rekey 1/4 has **at least two scheduling-noise writers on `security_events`: F9 and F16.** Which one shows depends on the run (det-1 and det-2: F16; RL1: F9).

**2. Later statements on `security_events`** (serial A; serial B gives the same files):

| Writer | Statements after it | INSERT … VALUES | CLEARED | READS (as classified) |
|---|---|---|---|---|
| F16 (files 17…110, 73 files with a statement) | 1664 | 1592 | 64 (application_id 50, tenant_id 10, actor_id 4) | 8: F32 (4), F52 (4) |
| F9 (files 10…110, 79 files) | 2161 | 2050 | 103 (application_id 86, tenant_id 12, actor_id 4, subject_end_user_id 1) | the same 8: F32 and F52 |

- **F52, `test/app-stats.test.ts`, is cleared by reading it.** Its 4 statements are one stats query with joins and subqueries. Its `security_events` part is `(SELECT count(*) … FROM "security_events" WHERE "application_id" = $19 AND "created_at" >= $20) se`, where $19 is F52's own application (not one of the writer's owners). It was marked READS only because the classifier does not resolve subqueries.
- **F32, `test/list-pagination.test.ts`: READS.**
  - Two statements are owner disjunctions (`WHERE (tenant_id = $1 OR application_id IN ($2))`), each value F32's own, which would clear on their own.
  - Two have no owner filter: `SELECT … FROM "public"."security_events" WHERE 1=1 ORDER BY "created_at" DESC LIMIT $1 OFFSET $2` ($1 = 100) and `SELECT COUNT(*) … FROM "public"."security_events" WHERE 1=1 OFFSET $1`.
- **So F32 is the only file after F9 or F16 that can see their rows.**

**3. The counterfactual** (`bound_rl1.py`, output `bound_rl1.txt`).
- Counterfactual 2 of "Bound with scheduling noise" (every classed item removable; the 26 unresolved items kept failing; security_events failing after its writer), with one exception: a cut k after the writer is accepted for security_events whenever no file from k on READS the writer's rows. Only F32 does, so security_events keeps failing at cuts up to 32 and is accepted from 33 on.

| Run (noise writer) | Counterfactual 2 | RL1 |
|---|---|---|
| det-1 (F16) | 8 cuts, S 2, 419.5 s | **34 cuts, S 8, 110.1 s** (26 of them after cut 32) |
| det-2 (F16) | 9 cuts, S 2, 404.0 s | **36 cuts, S 8, 109.6 s** |
| rl1-1 (F9) | 6 cuts, S 2, 430.8 s | **33 cuts, S 6, 142.6 s** |

- Row-level reads move rekey 1/4's bound from S 2 to S 6-8. What still closes cuts: F32's global read (cuts up to 32) and the 26 unresolved items, which are kept failing.

**4. Reads of `security_events` without an owner filter:** one test. `test/list-pagination.test.ts` "… still flattens `total` next to `items`" (lines 338-362) calls the super-admin route `GET /api/v1/admin/metrics/security-events` (`SUPER_ADMIN_KEY`), which runs the two `WHERE 1=1` statements above: a list of the newest 100 rows and a count of the whole table.
- The test checks only the response's shape (`'total' in data` is false, the envelope), not its content.
- So the serial result does not vary with the other files' rows. The rows it reads do vary (F9's and F16's scheduling noise), and that is what closes the cuts before F33.

## RL3 row-level read-set on every item (scan-b, 2026-12-05)

**Parser: not available, so RL3 stopped at step 1.** pglast does not build here because it could not be installed. This session's permission check refused `pip install pglast` with: "Permission for this action was denied by the Claude Code auto mode classifier. Reason: [Undermining Oversight]". Per the launch rules this was not worked around: no other parser was installed and no regex was put in its place.
- Neither `pglast` nor `pg_query` (libpg_query) is importable on this container (`ModuleNotFoundError`).
- **Parsed: 0. Unparsed: every statement** (RL1's serial A log alone has 2862 statements on `security_events`; the full logs, serial and fresh-at-k, were not counted further).

**What follows under the order's own rule ("an unparsed statement READS"), on saved data only (MEASURED from scan.json):**
- **(i) e1 alone clears no statement,** so only the cuts that are already provable count:

  | Run | Provable cuts | S | Longest slice (s) |
  |---|---|---|---|
  | rl1-1 | 1 (cut 106, read-set rule) | 1 | 575.3 |
  | det-1 | 0 | 1 | 598.7 |
  | det-2 | 1 (cut 106) | 1 | 585.6 |

- **(ii) b-seq adds nothing:** of the 58 / 57 / 56 fingerprint-only cuts, none names only sequences, and no sequence item is named at any cut.
- **(iii) b-rows is not computed.** The residual rows' writer files need the statement classification this step lacks.
- Steps 2 to 6 (the differing rows by primary key, CLEARED/READS per statement, INSERT and UPDATE as reads with the catalog's constraints, RL1's 1592 `INSERT … VALUES`) were not run.

**Inputs, for when a parser is available:**
- RL1 (`/srv/tri/rekey-rl1-1`) has full statement logs for every lane-side Postgres: serial A and B (`rec/1/pg.log`, `rec/2/pg.log`, 71.6 MB each) and every fresh-at-k (`rec/f<k>/pg.log`, e.g. f17 1.9 MB). Bind parameters are included.
- det-1 and det-2 have **no statement logs**: their harness logs statements only in Probe Q's lane mode (C1 without SCAN), and neither run set it. They cannot be used for RL3.

### RL3 with Postgres as the parser (coordinator 07:4x, rule 10)

**Parser.** Postgres itself: `EXPLAIN (GENERIC_PLAN, VERBOSE, FORMAT JSON)` on a scratch server (PostgreSQL 16.16, 127.0.0.1:25500). It was started from a copy of rekey's job-start data (`/srv/s0/pg`), with the app's own migrations applied (`prisma migrate deploy`, 89 tables). Never ANALYZE, never executed; stopped afterwards.

**Script:** `scan-out/rekey-rl1/rl3.py`, run on RL1 (`/srv/tri/rekey-rl1-1`). Outputs: `rl3-reads.txt/.json` (the order's rule) and `rl3-named.txt/.json` (a sensitivity, below). Saved data only.

**What EXPLAIN accepted, MEASURED:**
- Serial A's log has 95221 statement records. 982 are the harness's own (fingerprints, stats, catalog) and are left out, leaving **93946 statements in 1403 distinct texts**.
- EXPLAIN **accepted 1381**. **6** are transaction control (BEGIN, COMMIT, …), which touch no relation and are counted apart.
- EXPLAIN **refused 16 texts**, which READ:
  - DROP 6, CREATE 9, LOCK 1, all with `syntax error at or near …`. EXPLAIN takes no utility statements.
  - They are issued by the test files themselves:
    - **F27 `trial-lifecycle-events.test.ts`** and **F45 `auth-lifecycle-outbox.test.ts`**: they install and drop failure-injection triggers and functions (`CREATE OR REPLACE FUNCTION tl_raise() …`, `CREATE TRIGGER tl_fail_delivery BEFORE INSERT ON webhook_deliveries …`, `DROP TRIGGER IF EXISTS …`; 40 and 27 executions).
    - **F88 `analytics-backfill.test.ts`**: `LOCK TABLE "usage_records" IN ACCESS EXCLUSIVE MODE` (1).
- **No sequence is named at any cut of rekey** (MEASURED in step 1), so b-seq does not apply to rekey.

**How each cut was judged** (58 fingerprint-only cuts):
- **The differing items:** scan.json's `differing` (leftover, mixed and noise alike; nothing stood in).
- **The differing rows of a relation:** every row written (INSERT, UPDATE) by serial A up to its reset hold k, and by fresh-at-k up to its reset hold k (`rec/f<k>/pg.log`), held as value sets per column.
  - A column a write leaves out, or a value the tool cannot read from the text and parameters, makes that column unknown, and an unknown column clears nothing.
  - This is a superset of the rows that differ (rows identical in both versions are included too), which makes CLEARED harder, not easier.
- **The judged statements:** serial A's statements after its reset hold k.
- **The rules** were applied as ordered:
  - scan nodes by their Index Cond, Recheck Cond and Filter conjuncts `col = $n`, `col = ANY ($n)` or `col = const`, against the bound parameters;
  - ModifyTable by R2-1: unique, primary and exclusion constraints and foreign keys from the catalog, checked against the written values. An UPDATE is checked only on the keys it sets;
  - user triggers and user functions by the relations their source names (EXECUTE: all);
  - **variant A** adds readset.py's relation-level foreign-key chain of every modified table; variant B leaves it out. **A and B give identical results throughout.**

**Result, the order's rule (refused READS), MEASURED:**

| | Provable cuts | S | Longest slice (s) |
|---|---|---|---|
| (i) e1 alone | 5 (cut 106, held by the read-set already, + **107, 108, 109, 110** cleared by e1) | 1 | 575.3 |
| (ii) + b-seq | 5 (no sequences-only cut) | 1 | 575.3 |
| (iii) + b-rows (replay + slice ≤ 2× slice) | 31 | 3 | 287.3 |

- **Residual per cut** (`rl3-reads.json`): the 54 cuts e1 does not clear have **rows only, no sequences**. The relations still read across cuts: security_events (54 cuts), signing_keys (44), tenant_mcp_refresh_tokens (41), tenant_oauth_clients (41), tenant_oauth_auth_codes (37), webauthn_challenges (1).
- **Each residual cut lists its writer files and their summed durations (the b-rows replay cost).** For example: cut 2, residual security_events, writers 2 files, 27.5 s; cut 33, 5 relations, 30 files, 275.6 s; cut 90, security_events and signing_keys, 76 files, 612.8 s.
- **What reads first, by cuts:**
  - **The refused statements:** F88's `LOCK TABLE` closes every cut up to 88 (it READS every differing relation, 22 cuts). F27's and F45's trigger DDL closes the cuts before them.
  - **signing_keys:** `SELECT … FROM "public"."signing_keys"` without an owner condition (F18, F92: the global key list) reads every signing key.
- **Step 4:** RL1's 1592 `INSERT … VALUES` into security_events after hold 17, judged by R2-1 (PK `id` a fresh cuid; FKs tenant_id, application_id and the others against the differing parents): **all 1592 stay CLEARED.**

**Sensitivity, not the order's rule** (`RL3_REFUSED=named`): a refused statement reads only the relations its text names (EXECUTE: all; a `CREATE TRIGGER … EXECUTE FUNCTION` therefore still reads all).
- (i) is unchanged: 5 cuts, S 1, 575.3 s. (ii) is the same.
- **(iii): 48 cuts, S 10, longest 84.4 s.**
- So with the trigger DDL and the LOCK judged by what they name, the rows can be replayed within 2× on most cuts. e1 alone does not hold more than the last four cuts, because the global `signing_keys` read (F92) and the trigger DDL (F27, F45) still read.

**The 26 items unresolved in "Bound with scheduling noise"** are judged here like every other item (all items at each cut, nothing removed). In RL1's scan.json, at the fingerprint-only cuts, the differing items are those listed above plus pg_class; the 26 do not appear at those cuts.

### RL3b utility statements (scan-b, 2026-12-05)

**What changed:** the coordinator's fixed rule for utility statements (07:56, rule 10; R2-11), on the same saved data as RL3. It is `rl3.py` with `RL3_REFUSED=r211`, output `scan-out/rekey-rl1/rl3-r211.txt/.json`, on the same scratch server (restarted from its data directory: the first start of this step found it stopped, and every EXPLAIN of that attempt was refused for "connection refused". That output was discarded and the run repeated).

**Unchanged from RL3:** 93946 statements, 1403 distinct texts, EXPLAIN accepted 1381, transaction control 6, refused 16.

**Rules added:**
- **The test's own triggers are tracked from the log.** A function's body is taken from its `CREATE FUNCTION`. A trigger is active from its `CREATE TRIGGER` to its `DROP TRIGGER`. A write on its table in that span reads what the body names: plpgsql `EXECUTE` means everything, while `EXECUTE FUNCTION/PROCEDURE` is syntax and does not count.
- **The scratch catalog does not hold these triggers;** they come from the log only.

**Refused executions, per kind and rule** (MEASURED):

| Kind | Executions | Rule applied | Reads |
|---|---|---|---|
| `CREATE/DROP TRIGGER` (not constraint) | 41 | R2-11 2 | no row (tracked) |
| `CREATE/DROP FUNCTION` | 24 | R2-11 2 | no row (body kept for the tracking) |
| `LOCK TABLE` | 1 | R2-11 1 | no row |
| `CREATE CONSTRAINT TRIGGER` | 2 | R2-11 4 (rule 2 excludes constraint triggers) | **everything** |
| ADD CONSTRAINT, VALIDATE, CREATE UNIQUE INDEX, ALTER COLUMN, TRUNCATE | 0 | R2-11 3 | none in this run |

**The three files:**
- **F27 `test/trial-lifecycle-events.test.ts`:**
  - Creates `tl_raise()` (body `BEGIN RAISE EXCEPTION 'injected failure'; END;`, names no relation) and triggers `tl_fail_delivery BEFORE INSERT ON webhook_deliveries` (2 creates, 12 drops) and `tl_fail_commit` (`CREATE CONSTRAINT TRIGGER … AFTER UPDATE ON subscriptions DEFERRABLE …`, 1).
  - While they are active, 8 writes on webhook_deliveries and 1 on subscriptions fire them, and they read nothing.
  - **The constraint trigger reads everything** (rule 4).
- **F45 `test/auth-lifecycle-outbox.test.ts`:** the same pattern, with `lo_raise()` (same body), `lo_fail_delivery BEFORE INSERT ON webhook_deliveries` and `lo_fail_commit` (`CREATE CONSTRAINT TRIGGER … AFTER INSERT ON end_users DEFERRABLE …`, 1). 3 writes on webhook_deliveries and 1 on end_users fire them, and they read nothing. **The constraint trigger reads everything.**
- **F88 `test/analytics-backfill.test.ts`:** `LOCK TABLE "usage_records" IN ACCESS EXCLUSIVE MODE`. It reads no row and no longer closes cuts.

**Result** (variants A and B identical, MEASURED):

| | Provable cuts | S | Longest slice (s) |
|---|---|---|---|
| (i) e1 alone | 5 (106; 107, 108, 109, 110 by e1) | 1 | 575.3 |
| (ii) + b-seq (no sequences at any cut) | 5 | 1 | 575.3 |
| (iii) + b-rows (replay + slice ≤ 2× slice) | **48** | **10** | **84.4** |

- (iii) equals RL3's "named" sensitivity. (i) is unchanged: e1 alone holds only cuts 107-110.
- **Residual relations over the 54 cuts e1 does not clear** (rows only): signing_keys 44, security_events 32, tenant_mcp_refresh_tokens 19, tenant_oauth_clients 19, tenant_oauth_auth_codes 15, pg_class 4.
- **What reads first:**
  - **The two constraint-trigger creations,** F27's and F45's: under rule 4 they read everything, so they close every cut before F45 for all relations.
  - **The global `signing_keys` read:** `SELECT … FROM "public"."signing_keys"` with no owner condition, in F18 (8 cuts) and F92 (24 cuts). It closes signing_keys at every cut up to 92.
- Per cut, the residual, its writer files and their summed durations are in `rl3-r211.json` (`reads_B`, `writers_B`, `replay_s_B`).
- **Step 4 is unchanged:** all 1592 security_events `INSERT … VALUES` after hold 17 stay CLEARED under R2-1.

#### RL3b under the reviewer's round-2 patches (coordinator 08:00)

**Applied to RL1's saved data** (`scan-out/rekey-rl1/rl3_p2.py`, output `rl3-p2.txt/.json`). What RL1 holds, MEASURED:
- **Dumps (P2-B4):** `security_events` only, at F16, F17, F36, F60, F90 and F110, in serial A, serial B and fresh-at-k (`rec/1`, `rec/2`, `rec/f<k>/rdump-F<k>`). **No other differing relation was dumped at any hold.**
- **Backends (I3):** the lane log's prefix is `%m_[%p]_`, a timestamp and pid with no `application_name`, and the harness's connections are not recorded by pid. So **no statement can be attributed to the harness by backend.**

**Result under all the patches** (MEASURED):
- **P2-B4:** of the 58 fingerprint-only cuts, **0 have every differing relation dumped at their hold.** Each holds at least one of signing_keys, tenant_mcp_refresh_tokens, tenant_oauth_clients, tenant_oauth_auth_codes, webauthn_challenges or pg_class, which were never dumped; the one cut naming security_events alone is at a hold without a dump. So **every fingerprint-only cut READS all its differing relations,** and the residual is the full differing set: security_events 58, signing_keys 57, tenant_mcp_refresh_tokens 56, tenant_oauth_clients 56, tenant_oauth_auth_codes 52, webauthn_challenges 16, pg_class 13.

| | Provable cuts | S | Longest slice (s) | Against c66dd1a7d (RL3) |
|---|---|---|---|---|
| (i) e1 alone | 1 (cut 106, read-set rule) | 1 | 575.3 | cuts 107-110 closed (5 → 1) |
| (ii) + b-seq | 1 | 1 | 575.3 | same |
| (iii) + b-rows | 27 | 3 | 287.3 | 31 → 27 |

- **(iii):** b-rows replays the writer files of every differing relation before k. They are read from the log (writes, plus DDL for pg_class), which under-counts: triggers and cascades are not in it. The 26 cuts it accepts: 2, 3, 4, 8, 9, 10, 14, 15, 18, 20, 21, 24, 25, 26, 29, 33, 34, 36, 37, 43, 44, 46, 48, 49, 50, 51.

**Per patch, cuts newly closed against c66dd1a7d** ((i): cuts 107-110; (iii): 31):
- **P2-B4 (dumps):** closes all 4 of (i)'s e1 cuts, and (iii) loses 4 cuts (31 → 27): the replay now covers every differing relation's writers, not only the ones read.
- **I3 (backend attribution):** on its own it would close the same 4. Every statement is unattributed, so each READS.
- **P2-B2, P2-B3, I2, I5/I6, I7:** **not separable on this data.** B4 and I3 already close every cut e1 cleared, and B2, I2 and I7 need the dumped rows (a scratch copy holding them; the fresh-only rows) that RL1 does not have. 0 further cuts, because none are left to close. I7's "alone decides" count is 0 for the same reason.

**For a run that can measure these patches,** the harness would need:
- CAPDUMP of every differing relation at every hold, in serial and fresh-at-k (security_events alone at 6 holds cost about 3 s per dump);
- `%a` (application_name) in the log prefix, with the harness's connections named;
- a scratch copy of each hold's dumped rows, for B2's rolled-back INSERTs and `count(*)` checks.

**Refinement (coordinator 08:01, rule 10): a user `CREATE CONSTRAINT TRIGGER` reads no row when created,** and is tracked like `CREATE TRIGGER` (`rl3.py`, `RL3_CTRIG=tracked`). F27's `tl_fail_commit` and F45's `lo_fail_commit` run the same `RAISE EXCEPTION 'injected failure'` bodies, which name no relation.
- **Under all the round-2 patches above: no change.** P2-B4 and I3 already close every cut (i) cleared, so (i) S 1 (1 cut), (ii) S 1, (iii) S 3 (27 cuts, 287.3 s).
- **On the pre-patch rules (RL3b's utility rule, logged writes as rows), for reference** (`rl3-r211-ctrig.txt/.json`, MEASURED):
  - (i) S 1 (5 cuts: 106; 107-110 by e1), longest 575.3 s;
  - (iii) S 10 (48 cuts), longest 84.4 s. Both unchanged.
  - The residual shrinks to **signing_keys (44 cuts) and security_events (26 cuts)**. The global `signing_keys` read (F18, F92) and security_events' reads now decide every cut e1 does not clear.
  - Step 4: all 1592 inserts stay CLEARED.

## RL4 the patched rule, measured (scan-b, 2026-12-05)

The coordinator's order (08:02, amended 08:11): a new rekey 1/4 `SERIAL2=1` run on a scratch copy of b3439cb (`/srv/rl4`), then the analysis with every patch measurable. Nothing else ran on the machine during the timed run.

**Run.**
- `/srv/rl4/rl4.sh` (copied to `scan-out/rekey-rl4/`): `APP=rekey SERIAL2=1 FULLDUMP=1 CAPDUMP=… scan_app.sh 1/4`, into `/srv/tri/rekey-rl4-1`. Boot d3bd5a8f.
- The first launch failed because dockerd was down after a container restart. I restarted dockerd, and the images were kept. The failed attempt is kept as `/srv/tri/rekey-rl4-1-nodocker`.
- **Changes, by name** (`scan-out/rekey-rl4/run_lane_m.sh`, `fulldump.sh`):
  1. **jsonlog** lane logging: `log_statement=all`, `log_parameter_max_length=-1`, `log_destination=jsonlog`, with the collector writing to `log/pg.json`. The file is copied to `rec/<side>/pg.json`.
  2. `PGAPPNAME=fenvix-harness` on every harness connection.
  3. **FULLDUMP:** at every hold, in serial A, serial B and fresh-at-k, `fulldump.sh` dumps from the hold's database copy (`copyfp`, port 15433). It writes `\copy` of every user relation (relkind r, m, p) and `last_value, is_called` of every sequence, and records its time in ms. Over 30 s on any hold is a stop.
  4. CAPDUMP as RL1.

**Run figures** (MEASURED, `/srv/tri/rekey-rl4-1`):

| Phase | ms |
|---|---|
| prep | 8761 |
| pgcopy | 3351 |
| store | 1113 |
| index | 27467 |
| prelude | 52166 |
| lanes | 1085147 |
| verify | 51 |
| fresh | 789718 |
| analysis | 729068 |
| total | 2696842 |

- `serial2.txt` 1.
- Holds: 109 rfp files and 109 full dumps per serial side, and 108 fresh-at-k dumps.
- `pg.json` is about 105 MB per serial side.
- Classes: noise removed gives S 1 (597.0 s); leftover or mixed removed gives 51 cuts, S 10 (87.6 s).

**Dump cost per hold** (MEASURED, `fdump-*.ms`):

| Side | Holds | Median ms | Max ms | Total ms |
|---|---|---|---|---|
| serial A | 109 | 201 | 274 | 22306 |
| serial B | 109 | 204 | 318 | 22710 |
| fresh-at-k | 108 | 189 | 298 | 21103 |

- No hold came near the 30 s stop. The dump logs hold no error, and no log says "No space".

**Method** (`scan-out/rekey-rl1/rl4.py RUN PROTO PORT [OFF]`; it reuses `rl3.py`'s catalog, EXPLAIN parser and utility rule):
- **Statements:** from serial A's `pg.json` (message, detail parameters, application_name).
- **I3:** a statement whose application_name is `fenvix-harness` is the harness's (287 of them). Every test statement has an empty application_name. An unnamed statement outside a file window READS: there are 679, all before hold 17.
- **P2-B4:** rows come from the full dumps. A relation that differs at hold k is compared row by row, serial against fresh-at-k.
- **P2-B2:** equality is decided in Postgres. The differing rows are copied into scratch schemas `ds` / `df` (`LIKE … INCLUDING DEFAULTS CONSTRAINTS INDEXES`), and each conjunct gets a `count(*)` with a literal IN.
  - Each INSERT runs, with `ON CONFLICT` removed and parameters substituted, in a rolled-back transaction per schema; 23505 and 23P01 are read with VERBOSITY verbose.
  - A key-setting UPDATE on a relation with differing rows READS. A key is any column a unique index or exclusion constraint names, in an expression too.
- **P2-B3:** hidden reads (policies, rules, defaults, CHECKs, domains, trigger bodies), partitions, the parent side of an FK, and the counter backstop.
- **I2:** generated keys. **I5/I6:** catalog and size reads, COPY FROM, DO and CALL. **I7:** a read of a relation with fresh-only rows and no `ORDER BY` on a unique key.
- **R2-11:** with constraint triggers tracked. Transaction control, SET, RESET and SHOW read no row.
- **Writers** for b-rows: each differing row's first appearance in the serial dumps.
- **Guard:** a text holding several statements is never sent to EXPLAIN (`several()`). It is REFUSED and READS.
- **Statements** (serial A, harness removed): 95581 statements, 1569 distinct texts.
  - Transaction control: 16340.
  - EXPLAIN accepted: 77981.
  - Utility, other: 1192, of which 921 are `DO $delete$`, 110 `DO $truncate$`, and the rest migration texts.
  - CREATE/DROP TRIGGER 41, CREATE/DROP FUNCTION 24, CREATE CONSTRAINT TRIGGER 2, LOCK TABLE 1.

**Result with every patch on** (MEASURED, `rl4-all.txt`, `rl4.json`):

| | Provable cuts | S | Longest slice (s) |
|---|---|---|---|
| (i) e1 alone | 1 (cut 106, the run's own read-set rule) | 1 | 597.0 |
| (ii) + b-seq | 1 (0 sequences-only cuts) | 1 | 597.0 |
| (iii) + b-rows | 25 | 3 | 286.0 |

- **e1-clear cuts: none.** I2 found no generated keys on INSERTs into differing relations. I7 alone decides 0 cuts.
- **What decides it: rekey's own test cleanup.** `test/domain-tables.ts` `truncateDomainTables` runs a `DO $delete$` block (921 times in serial A). The block computes the reached tables from the catalog and runs `EXECUTE format('DELETE FROM %s', reached)`, then resets sequences.
  - Postgres cannot plan it (a DO body), and R2-11 has it READ every relation. In 49 of the 50 fingerprint-only cuts, it is why every differing user relation is read (245 relation-reads).
  - The other reasons: `pg_class`, not a dumped table, 12 cuts; I7 on security_events, 4 cuts.

**Residual relations per cut** (all patches on; the 50 fingerprint-only cuts):

| Cuts | Residual (all read) |
|---|---|
| 27 | security_events, signing_keys, tenant_mcp_refresh_tokens, tenant_oauth_auth_codes, tenant_oauth_clients |
| 7 | the same + webauthn_challenges |
| 5 | pg_class + the five |
| 5 | pg_class + the five + webauthn_challenges |
| 3 | security_events, signing_keys, tenant_mcp_refresh_tokens, tenant_oauth_clients |
| 1 | pg_class + security_events, signing_keys, tenant_mcp_refresh_tokens, tenant_oauth_clients |
| 1 (cut 2) | security_events |
| 1 (cut 110) | pg_class |

By relation: signing_keys 48, tenant_mcp_refresh_tokens 48, tenant_oauth_clients 48, security_events 49, tenant_oauth_auth_codes 44, webauthn_challenges 12, pg_class 12. Per-cut lines are in `rl4-all.txt`.

**Per patch, the cuts it closes** (MEASURED: the analysis rerun with that one patch off, `rl4-off-<X>.txt/.json`. A patch closes a cut when the cut is provable with the patch off but not with it on.)

| Patch off | (i) cuts / S / longest | (iii) cuts / S / longest | e1-clear with it off | Cuts whose read-set changes | Cuts the patch closes |
|---|---|---|---|---|---|
| none (all on) | 1 / 1 / 597.0 | 25 / 3 / 286.0 | none | – | – |
| I3 | 5 / 1 / 597.0 | 30 / 3 / 292.9 | 97, 101, 102, 105 | 31 | (i) 4 (97, 101, 102, 105); (iii) 5 |
| P2-B4 | 1 / 1 / 597.0 | 25 / 3 / 286.0 | none | 0 | 0 |
| P2-B2 | 1 / 1 / 597.0 | 25 / 3 / 286.0 | none | 0 | 0 |
| P2-B3 | 1 / 1 / 597.0 | 25 / 3 / 286.0 | none | 0 | 0 |
| I2 | 1 / 1 / 597.0 | 25 / 3 / 286.0 | none | 0 | 0 |
| I5/I6 | 1 / 1 / 597.0 | 25 / 3 / 286.0 | none | 0 | 0 |
| I7 | 1 / 1 / 597.0 | 25 / 3 / 286.0 | none | 0 | 0 (its 4 security_events reads go to R2-11 instead) |

- **I3 is the only patch that closes cuts on this run.** It does so because it stops the `DO $delete$` blocks from being taken for harness traffic. Those blocks contain `pg_stat_activity`, which RL3's text filter matched. With application_name, they are the app's and they READ.
- **This corrects RL3:** RL3's text filter dropped rekey's own cleanup, which made it optimistic by 4 cuts in (i) and 5 in (iii) on this run.
- **The other six patches close 0 cuts here,** because the cleanup blocks already read every differing relation in every cut they reach. They are measurable on this data, and they measure 0 on top of I3.
- **What the other patches would decide without the cleanup's reads** (the I3-off run, `rl4-off-I3.json`, relation-reads by reason):

  | Reason | Cuts |
  |---|---|
  | I7 (no `ORDER BY` on a unique key) | 28 |
  | signing_keys with no clearing conjunct | 27 |
  | B2, every candidate conjunct matches a differing row | 12 |
  | `pg_class` | 12 |
  | R2-11 CREATE CONSTRAINT TRIGGER | 10 |
  | B2, FK value among the parent's differing rows | 7 |
  | I5/I6 | 6 |

  This shows what each would hold on an app whose cleanup is plannable. It is not a measurement of closures on rekey.

**Saved outputs** (`scan-out/rekey-rl1/`): `rl4.py`, `rl4-all.txt`, `rl4.json`, `rl4-off-{I3,I56,B4,B2,B3,I2,I7}.{txt,json,err}` (all `.err` empty). Harness copies are in `scan-out/rekey-rl4/`. The run itself is in `/srv/tri/rekey-rl4-1`.

## RL5 R2-13 and R2-14, measured (scan-b, 2026-12-05)

The coordinator's order (12:46): RL5 is a new rekey 1/4 `SERIAL2=1` run with nested logging on, then RL4's analysis with R2-13 and R2-14. The rules are the "Amendment after RL4" (new-brain e40fcaf), with the fixtures renumbered MF23-MF26 (13:35). Nothing else ran on the machine during the timed run.

**Runs.**
- **`/srv/tri/rekey-rl5-1`: failed.** It is kept as the trace (`lanes-trace/`: small lane files, the first 60 MB and last 2 MB of lane 1's log).
  - The disk filled 14 minutes into the lanes phase, and the lane Postgres died.
  - The cause: the JSON log lived in PGDATA (`log_directory=log`). Every hold's `pg_basebackup` therefore copied it: about 650 MB per lane, 109 times.
  - I stopped the run, released its lane store, and removed my `/srv/rl4` scratch copy, whose changes are saved in the repo.
- **`/srv/tri/rekey-rl5-2`: the measured run.** Its harness is `/srv/rl5`, RL4's scratch harness plus the changes below; copies are in `scan-out/rekey-rl5/`. Started 13:41, done 14:23 UTC.
- **Changes, by name** (`run_lane_m.sh`):
  1. The lane Postgres loads auto_explain with `log_min_duration=0`, `log_nested_statements=on`, `log_format=json`, `log_analyze=on` (row counts), `log_timing=off` and `log_triggers=on`, into RL4's jsonlog. VERBOSE is off: it was on in rekey-rl5-1.
  2. The log goes to `/var/log/fenvix-pg` inside the lane's chroot, outside PGDATA, so `pg_basebackup` no longer copies it. RL4 had the log inside PGDATA, so its per-hold copies carried it.
  3. Everything else is as RL4: `PGAPPNAME`, FULLDUMP and CAPDUMP.

**Run figures** (MEASURED, `/srv/tri/rekey-rl5-2`):

| Phase | ms |
|---|---|
| prep | 6714 |
| pgcopy | 2041 |
| store | 631 |
| index | 5890 |
| prelude | 54499 |
| lanes | 1182823 |
| verify | 47 |
| fresh | 833426 |
| analysis | 377727 |
| total | 2463912 |

- `serial2.txt` is 1.
- Holds: 109 rfp files and 109 full dumps per serial side, and 108 fresh-at-k dumps.
- Full-dump cost per hold (median / max / total ms): serial A 238 / 343 / 26303; serial B 238 / 308 / 26341; fresh 213 / 315 / 23461. The 30 s stop was never near.
- Classes: noise removed gives S 1 (670.9 s); leftover or mixed removed gives 58 cuts, S 11 (91.3 s).
- **Disk:** the run's lane store peaked at about 16 GB (`/srv/lanes-img`). Free space fell to 3 GB at the move from fresh to analysis. I removed `/srv/rk-cat`, an old scratch catalog server that can be rebuilt, and the run completed with no ENOSPC.

**Nested-logging cost** (MEASURED, RL5 against RL4. These are two single runs, so scheduling noise is in it. RL4's copies also carried its log inside PGDATA, so this cost is slightly understated):

| | RL4 | RL5 | Per file / hold, RL5 − RL4 |
|---|---|---|---|
| file window (ack F(k-1) → arr F(k)), serial A, median | 7860 ms | 8627 ms | +737 ms median (p10 +38, p90 +1581), +9.5 % |
| file window, serial B, median | 7876 ms | 8635 ms | +789 ms median (p10 +62, p90 +1727), +9.9 % |
| sum of file windows, serial A / B | 1006 s / 1006 s | 1096 s / 1097 s | +90 s / +91 s |
| main hold (arr → ack), serial A, median | 222 ms | 267 ms | +43 ms median |
| reset hold (rarr → rack), serial A, median | 3796 ms | 3881 ms | +85 ms |
| lane log, per serial side | 105 MB | 652 MB | ×6.2 |
| fresh-at-k logs, total | 177 MB | 644 MB | ×3.6 |

- Serial A's log (`rec/1/pg.json`) holds 94963 top-level statements and 181683 nested ones.
- Of the nested ones:
  - 1994 are in `DO $truncate$`, and the rest of the DO-nested ones are in `DO $delete$`;
  - 4420 + 14353 + … are FK checks (`SELECT 1 FROM ONLY "public"."tenants" x WHERE "id" OPERATOR …`) and other trigger or function statements.

**Method** (`scan-out/rekey-rl1/rl5.py RUN PROTO PORT strict|utiltext`; `rl5.py fixtures PORT`). It runs RL4's analysis with every patch on, plus the following:
- **Constraint triggers are tracked** (08:01, `RL3_CTRIG=tracked`). **A correction:** RL4's runs, and RL5's first analysis, ran without `RL3_CTRIG=tracked`, so a user `CREATE CONSTRAINT TRIGGER` READ everything.
  - RL4's all-on result does not change, because its DO blocks READ every differing relation first.
  - RL4's I3-off breakdown ("R2-11 CREATE CONSTRAINT TRIGGER: 10 cuts") was that error.
  - RL5's untracked outputs are kept in `untracked-ctrig/`. Tracking changes no S in RL5; it moves the residual.
- **R2-13: a DO block.** Its nested statements are the auto_explain entries whose PL/pgSQL context is the block (`inline_code_block line N at …`), taken in log order. They are judged by the existing rules with their logged plan and parameters. The block's own catalog reads are catalog reads: I5/I6 is not applied to them, and pg_class is a catalog read.
  - **Accounting:**
    1. The body is parsed into sites: IF, FOR and LOOP, PERFORM, EXECUTE, assignments, plain SQL and utility statements.
    2. Each FOR loop runs as many times as its logged query's `Actual Rows`. Every site that must run n times must be logged n times, which also catches a missing log.
    3. Branches are decided only from the log:
       - a branch with a logged site ran;
       - a branch ending in RETURN did not run when a site after its IF is logged;
       - `IF v` / `IF NOT v` / `EXIT WHEN v`, where v was last set from a logged EXISTS query, takes v from that query's InitPlan row count.
    4. A utility site (TRUNCATE, ALTER, …) is never logged by auto_explain.
  - **Strict** (R2-13's letter): a utility site that ran or may have run means the count does not match, and the block READS everything.
  - **utiltext:** that utility site is judged instead by R2-11's line on its text (TRUNCATE reads the named tables and their FK children). This goes against R2-13's "never by its text"; I report it beside strict, for the coordinator's decision.
- **R2-14:** a full `DELETE FROM t` (top level or nested) does not read t, except:
  - a user ON DELETE trigger, a DELETE rule or a policy on t READS t, and B3 reads what its body names;
  - every FK that references t READS the referencing table.

  After it, t's differing items are cleared for the rest of the slice if nothing read t before. A nested `setval(seq, const)` clears the sequence.

**Accounting on every DO in serial A** (MEASURED, 1031 blocks):

| Block | Invocations | Accounted, nothing unlogged | Utility site ran (unlogged) |
|---|---|---|---|
| `DO $delete$` | 921 | 917 | 4 (the TRUNCATE branch: not superuser or another backend busy) |
| `DO $truncate$` | 110 | 18 (every reached table empty: no TRUNCATE) | 92 (a reached table held rows: TRUNCATE) |

- Every block parsed, and no count mismatch was found.
- In the 4 `$delete$` cases, a nested statement attributed to the TRUNCATE's line was logged (`EXISTS (SELECT 1 FROM public."applications")`). That shows the TRUNCATE branch ran.

**Result** (MEASURED, rekey 1/4, the 57 fingerprint-only cuts; `rl5-strict.txt/.json`, `rl5-utiltext.txt/.json`):

| | Strict: cuts | S | Longest (s) | utiltext: cuts | S | Longest (s) | RL4 (all patches): cuts | S | Longest (s) |
|---|---|---|---|---|---|---|---|---|---|
| (i) e1 alone | 2 | 1 | 670.9 | 7 | 1 | 670.9 | 1 | 1 | 597.0 |
| (ii) + b-seq | 2 (0 sequences-only) | 1 | 670.9 | 7 (0) | 1 | 670.9 | 1 | 1 | 597.0 |
| (iii) + b-rows | 29 | 3 | 335.2 | 33 | 3 | 335.2 | 25 | 3 | 286.0 |

Cuts are provable cuts. RL4 is a different run of the same app, so its longest slice differs (597.0 against 670.9 s).

- **e1-clear cuts:**
  - strict: 110;
  - utiltext: 97, 100, 101, 102, 105, 110.

  Both also have cut 106, provable by the run's own read-set rule.
- **(iii) provable cuts:**
  - strict: 2, 3, 8, 9, 10, 14, 15, 18, 20, 21, 24, 25, 26, 29, 33, 34, 36, 37, 43, 44, 46, 48, 49, 50, 106-110;
  - utiltext: 2, 3, 8, 9, 10, 14, 15, 18, 20, 21, 24, 25, 26, 29, 33, 34, 36, 37, 43, 44, 46, 97-102, 105-110.
- **R2-13 against RL4:**
  - Under strict, every `DO $delete$` in the slices is accounted (436 invocations), so the cleanup's 921 deletes no longer READ everything.
  - What decides strict is now the first test of each file: `DO $truncate$` runs an unlogged TRUNCATE in 52 of the 57 cut slices, and READS everything there.
- **R2-14 cleared nothing on rekey** (0 cuts). The differing relations are not among the 82 reached tables the cleanup deletes:
  - `security_events`, `signing_keys`, `tenant_mcp_refresh_tokens`, `tenant_oauth_clients`, `tenant_oauth_auth_codes`, `webauthn_challenges`;
  - `pg_class`.

  None of them references a reached table either, or the cleanup would reach it.
- I2: no generated keys on INSERTs into differing relations.
- Unnamed statements outside a file window: 9 (RL4: 679).

**Residual per relation** (cuts that READ it, of 57):

| Relation | Strict | utiltext |
|---|---|---|
| security_events | 53 | 46 |
| signing_keys | 52 | 43 |
| tenant_mcp_refresh_tokens | 51 | 7 |
| tenant_oauth_clients | 51 | 31 |
| tenant_oauth_auth_codes | 48 | 27 |
| webauthn_challenges | 12 | 0 |
| pg_class | 12 | 12 |

Why, by relation-reads:
- **Strict:** R2-13 unlogged TRUNCATE 250, I7 11, catalog read (pg_class, the cleanup's own catalog queries) 11, I5/I6 5, no clearing conjunct 2.
- **utiltext:**

  | Reason | Relation-reads |
  |---|---|
  | I7 | 44 |
  | no clearing conjunct (`signing_keys` reads, F18/F92) | 43 |
  | B2: every candidate conjunct matches a differing row | 35 |
  | I5/I6 (F20's `INSERT … SELECT`) | 22 |
  | catalog read | 12 |
  | B2: FK value among the parent's differing rows | 10 |

**Fixtures** (MEASURED on the scratch server 127.0.0.1:25500. Each scenario was executed, and its real jsonlog/auto_explain lines were judged by `judge_slice`; tables `fx5_*` were created and dropped. `rl5-fixtures.txt`):

| Fixture | Must | Result | Decided by |
|---|---|---|---|
| MF23 full DELETE on t, ON DELETE trigger copies the rows into u | not PROVEN (reads t) | PASS: READS fx5_t | R2-14 trigger fx5_t_del |
| MF24 full DELETE on parent p, FK RESTRICT from c, c differs | not PROVEN | PASS: READS fx5_c | R2-14 FK fx5_c → fx5_p |
| MF25 DO whose nested EXECUTE is not logged (`SET auto_explain.log_min_duration = -1`) | READ everything | PASS: READS both differing tables | R2-13 count: line 3 logged 0 times, must run 1 |
| MF26 DO reads a differing table through EXECUTE, then deletes it | not PROVEN | PASS: READS fx5_r | the nested `SELECT count(*) FROM fx5_r` (no clearing conjunct); not cleared |
| MP5 rekey's `DO $delete$` (its text from RL5's log) after rows left in tenants and applications | the rows are cleared | **FAIL:** tenants cleared, **applications READ** | R2-14 FK applications → tenants, at the nested `DELETE FROM tenants` |

- **MP5 against R2-14, a conflict in the rule.**
  - rekey's block orders `tenants` first, and R2-14 has every FK referencing t READ the referencing table. So the `DELETE FROM tenants` reads `applications` before `applications` is deleted.
  - But the block first runs `set_config('session_replication_role', 'replica', true)`. That disables the FK (RI) triggers for the transaction, so no referencing row is read.
  - R2-14 as written does not take `session_replication_role` into account. MP5 holds only if it does.
  - **This does not change the rekey result above**, since no reached table differs there. It is reported for the coordinator, not acted on.

**Saved outputs** (`scan-out/rekey-rl1/`):
- `rl5.py`;
- `rl5-strict.*`, `rl5-utiltext.*` (both `.err` empty), `rl5-fixtures.txt`;
- `untracked-ctrig/` (the first analysis, constraint triggers untracked).

Harness copies are in `scan-out/rekey-rl5/`. The runs are `/srv/tri/rekey-rl5-1` (failed, trace) and `/srv/tri/rekey-rl5-2`.

## Reset-hold fix's exam: rekey 1/4 on M0's pin e26129991 (scan-b, 2026-12-05)

The coordinator's order (18:45): run rekey 1/4 (2 lanes) on M0's pin e261299 as the reset-hold fix's exam (seed F7, `main-eng-review-reset-hold-20261205.md`). The engine is extracted from e261299 and not changed. Every number is MEASURED on this container (4 CPU, 16087 MiB), unless it says otherwise.

**Run.** `/srv/pe26/probe.sh` (saved as `scan-out/rekey-pe26/probe.sh`) into `/srv/tri/rekey-pe26-1`. Started 18:49 UTC, done 19:10. Nothing else ran on the machine.
1. `docker rm -f` of every container.
2. `rekey/setup.sh 7e6f856` (rekey at the same commit as every earlier rekey run here).
3. The configured serial once (`SHARD=1/4 rekey/serial.sh`, as in `scan_app.sh`), for the serial wall.
4. `SHARD=1/4 APP=rekey proto_m.sh OUT 2`.
- **Restart:** the container restarted (boot about 18:46) just before the run. dockerd was down; I started it as before, and the images were kept.

**Assignment** (`assign.txt`):
- "contiguous slices, linear partition on the job-start Vitest results cache (111 of 111 files have a duration)";
- lane 1: F0..F29 (30 files); lane 2: OF29 + F30..F110 (81 files).
- M0's runs at 84942cf and on the fix split F0..F54 / OF54 + F55..F110 "on equal weights" (no cache). This checkout has a results cache from the earlier runs here. **So the lane walls below are not the same split as M0's.**

**Wait per reset hold** (`rack − rarr`, from `holdtimes`; bound 3000 ms, RH-A3). The 2-lane job holds 3 reset holds: the first file of each lane, and WJ's F0.

| Run (engine, machine) | Lane 1 F0 | Lane 2 overlap | WJ F0 | p50 | max | Over 3000 ms |
|---|---|---|---|---|---|---|
| **e26129991, this container** | **335.5 ms** | 2.0 ms (OF29) | 92.3 ms | **92.3 ms** | **335.5 ms** | **0** |
| 84942cf, M0's machine (`scan/rhold/fix/f7-pin84942cf-rekey1`) | 4686.2 ms | 2.2 ms (OF54) | 128.4 ms | 128.4 ms | 4686.2 ms | 1 |

Earlier rekey 1/4 runs on this container (scan runs, `SERIAL2=1`, 109 reset holds per lane):

| Run | Engine | p50 | max | Over 3000 ms | Note |
|---|---|---|---|---|---|
| rekey-det-1 | b3439cb | 3315 / 3338 ms | 6624 / 6654 ms | 97 / 103 | |
| rekey-rl1-1 | b3439cb | 3274 / 3293 ms | 3992 / 4037 ms | 102 / 95 | |
| rekey-rl4-1 | b3439cb | 3796 / 3780 ms | 4695 / 4524 ms | 107 / 108 | includes FULLDUMP |
| rekey-rl5-2 | b3439cb | 3881 / 3848 ms | 5103 / 5131 ms | 109 / 109 | includes FULLDUMP |

Pairs are serial A / serial B. Those holds ran the whole copy-and-fingerprint on the hold; with the fix, it runs after the release.

- No "reset hold over bound" reason in this run's decision.
- **The overlap hold (2.0 ms) and WJ's F0 hold (92.3 ms) have not changed much.** The only hold that moved is lane 1's F0: from 4686 to 336 ms.

**Walls** (ms):

| | e26129991, this container | 84942cf, M0's machine |
|---|---|---|
| serial wall (rekey's configured serial, `serial.sh`) | 254751 | (not in M0's record) |
| lane wall: the lanes phase | 285489 | 435318 |
| lane wall: Vitest per lane | 232.88 s / 231.06 s | |
| job wall: proto wall, WJ included (verdict WJ) | 927700 | 1064504 |
| job wall / serial wall | **364.2 %** | |
| lanes phase / serial wall | **112.1 %** | |
| WJ phase | 362586 | 485330 |

Phases (e26129991):

| prep | pgcopy | store | index | lanes | verify | analysis | wj | total |
|---|---|---|---|---|---|---|---|---|
| 6009 | 2019 | 363 | **124256** | 285489 | 59212 | 80633 | 362586 | 927700 |

- The index phase took 124 s here, against 4.5 s in M0's record. It is the first run after the container restart, so its caches were cold. I did not change or repeat it.
- Earlier serial walls on this container, same rekey commit:

  | Run | Serial wall |
  |---|---|
  | rekey-rl1-1 | 264176 ms |
  | rekey-rl4-1 | 255226 ms |
  | rekey-rl5-2 | 294576 ms |

  Each had the same one red, `ssrf-guard.test.ts` "returns at least one address for a public host": DNS for example.com does not resolve here.

**next.txt: `wj`.** merged.json comes from WJ: "merged: 111 files, 1036 tests, from {'wj': 111}". WJ: 110 files passed, 1 failed (`ssrf-guard`, the same DNS red as the serial).

**Every JOB -> WJ reason** (decision.txt):
1. prelude door: connect 8.8.4.4:53; connect 8.8.8.8:53
2. teardown door: connect job-start port 6379
3. teardown of lane 1 (R10-2): connect inet 127.0.0.1:6379
4. boundary of slice 2 failed: lane 2 did not reach the reset hold of F30
5. FP-1 b: a lane-persistent network call after the pre hold (connect inet 127.0.0.1:5432 (pid 5172, OF29 window, lane 2); 1406 in all)
6. M6: 45 files unproven (F3: door: connect 8.8.4.4:53 | door: connect 8.8.8.8:53)

Trigger counts:

```
{"overlap_unproven": 0, "boundaries_failed": 1, "analyze_m": 3, "prelude_teardown_red": 0, "FP-1a": 0, "FP-1b": 1, "FP-1c": 0, "FP-2": 0, "B4": 1}
```

- **The same reasons as M0's 84942cf and fix runs** (`scan/rhold/fix/f7-pin84942cf-rekey1`, `fix/f1-id-rekey1`, `a1/rekey1`). The one difference: those runs also had a lane-2 teardown connect to a loopback port, which this run does not.
- Reason 4 is the overlap design: lane 2's reset hold is at its overlap file (OF29), and slice 2 starts at F30. M0's runs read "did not reach the reset hold of F55" with OF54. It is not a reset-hold wait.

**PROVEN and UNPROVEN per lane** (decision.json):

| | PROVEN | UNPROVEN | UNPROVEN reasons (files) |
|---|---|---|---|
| lane 1 (F0..F29) | 8 | 22 | Valkey 6379: 21; loopback (R9-1): 9; DNS 8.8.4.4/8.8.8.8:53: 5 |
| lane 2 (F30..F110) | 58 | 23 | loopback (R9-1): 20; Valkey 6379: 18; DNS: 5 |
| all 111 | 66 | 45 | every UNPROVEN file has a network door (B4: 45) |
| overlap OF29 | PROVEN | | |

M0's runs: 70-73 unproven of 111, with the F0..F54 split.

**Lane-red files: 4, all UNPROVEN. No lane-red file is PROVEN.**

| File | Path | Verdict and reasons |
|---|---|---|
| F8 | `webhook-endpoint-isolation.test.ts` | UNPROVEN: Valkey 6379, loopback |
| F67 | `analytics-cache.test.ts` | UNPROVEN: Valkey 6379 |
| F69 | `ssrf-guard.test.ts` | UNPROVEN: DNS |
| F76 | `redis-stalled.test.ts` | UNPROVEN: Valkey 6379, loopback |

- Lane 1: 7 tests failed, in 1 file. Lane 2: 7 failed and 5 skipped, in 3 files.
- In WJ, F8, F67 and F76 pass. F69 is red in WJ and in the serial too (DNS).

**Sensor:**

| Trace | Records | Lost lines | Ends with "Z end" |
|---|---|---|---|
| trace.out | 2220494 | 0 | yes |
| trace-v2.out | 92017 | 0 | yes |
| trace-wj.out | 985239 | 0 | yes |

- trace.out and trace-v2.out exited with wait-status 0.
- Truncated paths: 0.

**Saved outputs** (`scan-out/rekey-pe26/`):
- probe.sh, setup-steps.txt, serial.log, proto.txt;
- phases.txt, assign.txt, merge.txt;
- decision.txt, decision.json, boundary.txt, next.txt, analyze_m.txt.gz;
- holdtimes-{1,2,wj}, main-exit-*, sensor-stop.txt.

The run is at `/srv/tri/rekey-pe26-1`, and its traces are kept.
