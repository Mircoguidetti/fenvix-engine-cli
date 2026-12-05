// secsup: the lane-persistent seccomp supervisor of CR-M0-P2 (toy fx35). Started detached in the prelude: it opens
// /tmp/x (which lane 1 rewrites), then serves /tmp/secsup.sock. A client sends its listener fd (SCM_RIGHTS) and a fd
// number N; secsup receives the client's next notification and installs /tmp/x on N with SECCOMP_IOCTL_NOTIF_ADDFD and
// SECCOMP_ADDFD_FLAG_SETFD (no path lookup by the client), then lets the call return 0.
#define _GNU_SOURCE
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <linux/seccomp.h>
int main(void) {
  int x = open("/tmp/x", O_RDONLY | O_CREAT, 0644);
  int s = socket(AF_UNIX, SOCK_STREAM, 0); struct sockaddr_un a = { .sun_family = AF_UNIX };
  strcpy(a.sun_path, "/tmp/secsup.sock"); unlink(a.sun_path);
  if (bind(s, (void *)&a, sizeof a) || listen(s, 16)) { perror("bind"); return 2; }
  for (;;) {
    int c = accept(s, 0, 0); if (c < 0) continue;
    int n; char cb[CMSG_SPACE(sizeof(int))]; struct iovec v = { &n, sizeof n };
    struct msghdr m = { .msg_iov = &v, .msg_iovlen = 1, .msg_control = cb, .msg_controllen = sizeof cb };
    if (recvmsg(c, &m, 0) <= 0 || !CMSG_FIRSTHDR(&m)) { close(c); continue; }
    int l; memcpy(&l, CMSG_DATA(CMSG_FIRSTHDR(&m)), sizeof l);
    struct seccomp_notif q; memset(&q, 0, sizeof q);
    if (ioctl(l, SECCOMP_IOCTL_NOTIF_RECV, &q) == 0) {
      struct seccomp_notif_addfd ad = { .id = q.id, .flags = SECCOMP_ADDFD_FLAG_SETFD, .srcfd = x, .newfd = n };
      ioctl(l, SECCOMP_IOCTL_NOTIF_ADDFD, &ad);
      struct seccomp_notif_resp r = { .id = q.id, .val = 0, .error = 0, .flags = 0 };
      ioctl(l, SECCOMP_IOCTL_NOTIF_SEND, &r); }
    close(l); close(c); }
}
