# rd32: CR-M0-P3, a static i386 image (int 0x80 system calls, which the syscall tracepoints do not see): it opens
# /tmp/x, reads up to 64 bytes and writes them to stdout. Built: as --32 rd32.s -o rd32.o && ld -m elf_i386 -o rd32 rd32.o
.globl _start
.section .data
p: .asciz "/tmp/x"
.section .bss
.lcomm b, 64
.section .text
_start:
 movl $5, %eax; movl $p, %ebx; xorl %ecx, %ecx; int $0x80
 movl %eax, %ebx; movl $3, %eax; movl $b, %ecx; movl $64, %edx; int $0x80
 movl %eax, %edx; movl $4, %eax; movl $1, %ebx; movl $b, %ecx; int $0x80
 movl $1, %eax; xorl %ebx, %ebx; int $0x80
