// fdtool CASE : one fd case of the cross-lane fix fixtures (stage 2, F6-F12), run by a lane-2 test file.
// It talks to fdsrv (a lane-persistent helper started in the prelude: toy/fdtool/fdsrv.py) over /tmp/fdsrv.sock and
// receives fds by SCM_RIGHTS: "x" is /tmp/x, "tool" is /tmp/tool, both opened by fdsrv before the window. N is the
// number the case fstats at the end (fstat = statx(N, "", AT_EMPTY_PATH): an fd lookup).
#define _GNU_SOURCE
#include <fcntl.h>
#include <sched.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/un.h>
#include <sys/wait.h>
#include <linux/openat2.h>
static int recvfd(const char *what) {
  int s = socket(AF_UNIX, SOCK_STREAM, 0); struct sockaddr_un a = { .sun_family = AF_UNIX };
  strcpy(a.sun_path, "/tmp/fdsrv.sock"); if (connect(s, (void *)&a, sizeof a)) { perror("connect"); exit(2); }
  write(s, what, strlen(what)); char b; char c[CMSG_SPACE(sizeof(int))]; struct iovec v = { &b, 1 };
  struct msghdr m = { .msg_iov = &v, .msg_iovlen = 1, .msg_control = c, .msg_controllen = sizeof c };
  if (recvmsg(s, &m, 0) <= 0) { perror("recvmsg"); exit(2); }
  int fd; memcpy(&fd, CMSG_DATA(CMSG_FIRSTHDR(&m)), sizeof fd); close(s); return fd;
}
// the lookup Node makes for fs.fstat: statx(fd, "", AT_EMPTY_PATH) (glibc 2.39's fstat() is the fstat syscall, which
// carries no path and so is no recorded lookup at all)
static void look(int n) { struct statx sx; syscall(SYS_statx, n, "", AT_EMPTY_PATH, STATX_BASIC_STATS, &sx); }
static int N;
static int sib(void *arg) { int x = recvfd("x"); dup2(x, N); close(x); return 0; }
int main(int argc, char **argv) {
  const char *c = argv[1];
  if (!strcmp(c, "F6")) { N = open("/tmp/a6", O_RDONLY | O_CREAT, 0644); int m = recvfd("x"); dup2(m, N); look(N); }
  else if (!strcmp(c, "F7")) { N = open("/tmp/a7", O_RDONLY | O_CREAT, 0644); close(N); int x = recvfd("x"); look(x); }
  else if (!strcmp(c, "F8") || !strcmp(c, "F8b")) {
    N = open("/tmp/a8", O_RDONLY | O_CREAT, 0644); char *stk = malloc(1 << 16);
    int fl = !strcmp(c, "F8") ? (CLONE_FILES | SIGCHLD) : (CLONE_VM | CLONE_THREAD | CLONE_SIGHAND | CLONE_SYSVSEM);
    int p = clone(sib, stk + (1 << 16), fl, 0);
    if (!strcmp(c, "F8")) waitpid(p, 0, 0); else sleep(1);
    look(N); }
  else if (!strcmp(c, "F9")) {   // no O_CLOEXEC, then exec: the new image fstats it (the path is not lane 1's)
    if (argc > 2) { look(atoi(argv[2])); return 0; }
    int n = open("/tmp/own9", O_RDONLY | O_CREAT, 0644); char b[16]; sprintf(b, "%d", n);
    execl("/proc/self/exe", "fdtool", "F9", b, (char *)0); }
  else if (!strcmp(c, "F9b") || !strcmp(c, "F9c") || !strcmp(c, "F9d")) {   // the bit set, exec, an SCM_RIGHTS fd lands on N
    if (argc > 2) { int want = atoi(argv[2]); int x = recvfd("x"); if (x != want) { dup2(x, want); close(x); } look(want); return 0; }
    int n;
    if (!strcmp(c, "F9d")) { struct open_how h = { .flags = O_RDONLY | O_CREAT | O_CLOEXEC, .mode = 0644 }; n = syscall(SYS_openat2, AT_FDCWD, "/tmp/own9b", &h, sizeof h); }
    else { n = open("/tmp/own9b", O_RDONLY | O_CREAT, 0644); if (!strcmp(c, "F9b")) fcntl(n, F_SETFD, FD_CLOEXEC); else ioctl(n, FIOCLEX); }
    char b[16]; sprintf(b, "%d", n); execl("/proc/self/exe", "fdtool", c, b, (char *)0); }
  else if (!strcmp(c, "F10")) {   // close_range over N, a socket lands on N, fstat N
    N = open("/tmp/a10", O_RDONLY | O_CREAT, 0644); syscall(SYS_close_range, N, N, 0); int s = socket(AF_INET, SOCK_STREAM, 0); look(s); }
  else if (!strcmp(c, "F12")) {   // fexecve of /tmp/tool, received from fdsrv
    int t = recvfd("tool"); char *av[] = { "tool", 0 }, *ev[] = { 0 }; fexecve(t, av, ev); perror("fexecve"); return 3; }
  else if (!strcmp(c, "F5b")) {   // must pass: open a path lane 1 never wrote, fstat it
    N = open("/usr/bin/env", O_RDONLY); look(N); }
  return 0;
}
