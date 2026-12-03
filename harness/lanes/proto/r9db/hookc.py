# hookc.py SOCKET WORDS... : one request to hookd.py; prints its JSON answer
import socket, sys
s = socket.socket(socket.AF_UNIX); s.connect(sys.argv[1]); s.sendall((' '.join(sys.argv[2:]) + '\n').encode())
print(s.makefile().readline().strip())
