# rss.py OUT_TIME STDOUT_FILE CMD... : runs CMD (stdout+stderr to STDOUT_FILE), writes "<peak RSS KB> KB <wall s> s" (wait4 ru_maxrss)
import os, subprocess, sys, time
o, f, cmd = sys.argv[1], sys.argv[2], sys.argv[3:]
t = time.time(); p = subprocess.Popen(cmd, stdout=open(f, 'w'), stderr=subprocess.STDOUT)
_, st, ru = os.wait4(p.pid, 0)
open(o, 'w').write('%d KB %.1f s exit %d\n' % (ru.ru_maxrss, time.time() - t, os.waitstatus_to_exitcode(st)))
