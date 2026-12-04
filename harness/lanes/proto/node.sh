#!/bin/bash
# node.sh VERSION : installs Node VERSION from nodejs.org at /opt/node<VERSION> if absent (the apps' CI Node versions;
# this machine's image has /opt/node24 only). Prints the bin directory.
V=$1; D=/opt/node$V
[ -x $D/bin/node ] || { mkdir -p $D && curl -sSfL --max-time 600 https://nodejs.org/dist/v$V/node-v$V-linux-x64.tar.xz | tar -xJ -C $D --strip-components=1; } >&2
echo $D/bin
