// threxec: a non-leader thread calls execve (the kernel's de_thread gives it the leader's pid)
#include <pthread.h>
#include <stdio.h>
#include <unistd.h>
#include <sys/syscall.h>
static void *t(void *a) { printf("thread tid %ld\n", (long)syscall(SYS_gettid)); fflush(stdout); char *av[] = {"true", 0}; execv("/bin/true", av); return 0; }
int main(void) { pthread_t th; printf("leader pid %d\n", getpid()); fflush(stdout); pthread_create(&th, 0, t, 0); pthread_join(th, 0); return 0; }
