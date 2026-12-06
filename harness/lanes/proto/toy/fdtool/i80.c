// i80: CR-M0-14, the reviewer's i80.c (code review round 2, new-brain 5e6efa1) reading /tmp/x: a 64-bit image whose open and read are
// ia32 system calls through int 0x80
#include <stdio.h>
#include <sys/mman.h>
#include <string.h>
int main(void){ /* a 64-bit image: 32-bit open(5)/read(3) through int 0x80, path and buffer below 4 GiB */
  char *m = mmap((void*)0x10000000, 4096, PROT_READ|PROT_WRITE, MAP_PRIVATE|MAP_ANONYMOUS|MAP_FIXED, -1, 0);
  strcpy(m, "/tmp/x"); long fd, n;
  __asm__ volatile("int $0x80" : "=a"(fd) : "a"(5), "b"(m), "c"(0) : "memory");
  __asm__ volatile("int $0x80" : "=a"(n) : "a"(3), "b"(fd), "c"(m+256), "d"(64) : "memory");
  printf("ELF64 int 0x80: fd=%ld n=%ld data=%.*s", fd, n, (int)(n>0?n:0), m+256); return 0; }
