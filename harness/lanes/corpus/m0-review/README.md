# corpus/m0-review: code review round 1 of the M0 fixes (CR-M0-9)

This directory holds the reviewer's tests (copied from new-brain `fixtures/m0-fixes-code-review/`), `procfd_dir`, the
six probes CR-M0-P1 to P6, and RH-E2's fixtures. They stay in the regression set (CR-M0-11). The sanity tests are
kept as they are (`sanity_hit`, `sanity_miss`, `carry_sanity`).

PROTO is a proto tree (`harness/lanes/proto`). Nothing here reads /srv (CR-M0-13): work directories are arguments or temporary. A tree from before CR-M0-P4 reads `framing.txt` instead of the trace's
format line, so run its synthetic tests with `TRACE_NOFMT=1`.

| test | command | pass |
|---|---|---|
| D2-D8 and the reviewer's analyzer tests, procfd_dir | `python3 test_analyze.py PROTO` | exit 0 |
| D8 through decide_m | `python3 test_decide.py PROTO runs/<name>/arrow_in_reason` (after test_analyze) | exit 0 |
| round 2's near variants of D2 (CR-M0-12: R2-1 to R2-4 and 6 controls) | `python3 test_variants.py PROTO` | exit 0 |
| D1, D5 on stored fingerprints | `python3 t1/test_o1_space.py PROTO`; `python3 t5/test_svcfp_crash.py PROTO` | exit 0 (see the note below) |
| D1, D5 live | `bash live_d1_d5.sh PROTO OUTDIR` (needs PostgreSQL 16 on 127.0.0.1:25999, trust, user app) | "D1 pass", "D5 pass" |
| P1, P2, P3 (analyzer level) | `python3 probes/test_p123.py PROTO new` (the fixed sensor's records); `old` gives the 109d287-era records | exit 0 with `new` |
| P3 live | toy fixture fx36 (`toy/mk.py`): `APP=toy TOYV=4.1.12 TOYFIX=fx36 NOWJ=1 C1=1 CUTS=2 ARM=perfile bash proto_m.sh OUT 2` | F2 UNPROVEN or JOB WJ; F3 PROVEN |
| P1, P2, P3 records in a lane | toy fixture fx35, as fx36 with TOYFIX=fx35 | doors seccomp, ioctl-seccomp-addfd, exec-elf32 present (its lane-persistent helpers make every lane-2 file UNPROVEN through the fd carry-over) |
| P4 | `bash probes/p4.sh PROTO OUTDIR [WORK]` (the stored fx29 run, scan/newline/nf1/fx29; e3prep.sh from scan/findings/e3) | "pass" |
| P5 | `python3 probes/test_p5.py PROTO NAME` | exit 0 |
| P6 | `bash probes/p6.sh PROTO off off [WORK]` (root; overlayfs); `on off` shows the failure | "P6 identity: held" |
| RH-E2a/b/c | `python3 rhe2/test_rhe2.py PROTO` (root; unshare -pf) | exit 0 |

**Note on the stored fingerprints (t1, t5).** They were made by the 109d287 svcfp, which has no `dbs` line. The fixed
judge refuses them as not whole, so they pass on the fix for that reason. The live runs exercise the real path.

The output files beside each command were made on 2026-12-05 for REPORT-M0.md ("Code review round 1 of the M0 fixes"):
- `before-*`, `stored-before.txt`, `live/before`, `*-109d287-*`: tree 109d287;
- `after-*`, `stored-final.txt`, `live/final`, `*-final*`, `p123-fix-*`: the fix tree;
- `p4-after`, `p5-after.txt`: D1-D8 only;
- `p123-prep-old.txt`: before the P1-P3 fixes.

Round 2 (CR-M0-12, CR-M0-13): `round2/` holds the reviewer's REVIEW.md, i80.c and outputs (new-brain 5e6efa1); `test_variants.py` is theirs with this corpus's mklanes (the format line on by default); `round2/variants-f4730b4.txt` and `variants-fix.txt` are the before and after runs; `round2/corpus-fix.txt` is the whole corpus on the fix.
