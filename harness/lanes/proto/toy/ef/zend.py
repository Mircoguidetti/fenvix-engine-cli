# zend.py DIR... : engine findings E2 makes "Z end" (the sensor's END line) the required last line of a trace. Fixture
# traces written before E2 have none; this appends it to DIR/trace.out and DIR/trace-*.out, as the sensor would. A
# fixture that should end without it (the sensor killed) is built without this step.
import glob, sys
for d in sys.argv[1:]:
    for p in [d + '/trace.out'] + glob.glob(d + '/trace-*.out'):
        try: b = open(p, 'rb').read()
        except FileNotFoundError: continue
        if b.rstrip(b'\n').split(b'\n')[-1] != b'Z end': open(p, 'wb').write(b + (b'' if b.endswith(b'\n') or not b else b'\n') + b'Z end\n')
