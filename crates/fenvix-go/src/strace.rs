//! The strace dependency parser lives in `detpy_core::strace` (block F build, decision B1: one parser for the
//! Go skip path and the install trace of `fenvix-light`). This module re-exports it unchanged; its tests stay here.

pub use detpy_core::strace::*;

#[cfg(test)]
mod tests {
    use super::*;

    fn log(lines: &str) -> Parsed {
        let dir = tempfile::tempdir().unwrap();
        let p = dir.path().join("log");
        std::fs::write(&p, lines).unwrap();
        parse(&p, "/repo/pkg").unwrap()
    }

    #[test]
    fn segments_kinds_and_outputs() {
        let p = log(concat!(
            "10 openat(AT_FDCWD</repo/pkg>, \"/etc/hosts\", O_RDONLY|O_CLOEXEC) = 3</etc/hosts>\n",
            "10 access(\"/__fenvix_marker__/B/0\", F_OK) = -1 ENOENT (No such file or directory)\n",
            "10 openat(AT_FDCWD</repo/pkg>, \"testdata/a.txt\", O_RDONLY|O_CLOEXEC) = 3</repo/pkg/testdata/a.txt>\n",
            "10 newfstatat(AT_FDCWD</repo/pkg>, \"testdata/run.sh\", {st_mode=S_IFREG|0755, st_size=2, ...}, 0) = 0\n",
            "10 readlinkat(AT_FDCWD</repo/pkg>, \"testdata/current\", \"v1.txt\", 128) = 6\n",
            "10 newfstatat(AT_FDCWD</repo/pkg>, \"testdata/opt\", 0xc0, 0) = -1 ENOENT (No such file or directory)\n",
            "10 mkdirat(AT_FDCWD</repo/pkg>, \"/tmp/T1/001\", 0777) = 0\n",
            "10 openat(AT_FDCWD</repo/pkg>, \"/tmp/T1/001/x\", O_RDWR|O_CREAT|O_TRUNC|O_CLOEXEC, 0666) = 3</tmp/T1/001/x>\n",
            "10 openat(AT_FDCWD</repo/pkg>, \"/tmp/T1/001/x\", O_RDONLY|O_CLOEXEC) = 3</tmp/T1/001/x>\n",
            "10 openat(AT_FDCWD</repo/pkg>, \"out.txt\", O_WRONLY|O_CREAT|O_TRUNC|O_CLOEXEC, 0666) = 3</repo/pkg/out.txt>\n",
            "10 openat(AT_FDCWD</repo/pkg>, \"out.txt\", O_RDONLY|O_CLOEXEC) = 3</repo/pkg/out.txt>\n",
            "10 openat(AT_FDCWD</repo/pkg>, \"testdata\", O_RDONLY|O_CLOEXEC|O_DIRECTORY) = 3</repo/pkg/testdata>\n",
            "10 getdents64(3</repo/pkg/testdata>, 0xc0 /* 4 entries */, 8192) = 112\n",
            "10 access(\"/__fenvix_marker__/X/0\", F_OK) = -1 ENOENT (No such file or directory)\n",
        ));
        let pkg = &p.segments[&-1];
        assert!(pkg.content.contains("/etc/hosts"));
        let t = &p.segments[&0];
        assert!(t.content.contains("/repo/pkg/testdata/a.txt"));
        assert!(t.meta.contains("/repo/pkg/testdata/run.sh"));
        assert!(t.lmeta.contains("/repo/pkg/testdata/current"));
        assert!(t.meta.contains("/repo/pkg/testdata/opt"));
        assert!(t.lists.contains("/repo/pkg/testdata"));
        assert!(!t.content.contains("/tmp/T1/001/x"), "under a created dir");
        assert!(!t.content.contains("/repo/pkg/out.txt"), "truncated first: output");
        assert!(p.changed("/repo/pkg/out.txt") && p.changed("/repo/pkg") && !p.changed("/repo/pkg/testdata/a.txt"));
        assert!(!p.changed("/repo"), "a grandchild changed: the listing of /repo did not");
    }

    #[test]
    fn read_then_rewritten_stays_an_input() {
        let p = log(concat!(
            "10 access(\"/__fenvix_marker__/B/0\", F_OK) = -1 ENOENT (No such file or directory)\n",
            "10 openat(AT_FDCWD</r>, \"state.txt\", O_RDONLY|O_CLOEXEC) = 3</r/state.txt>\n",
            "10 access(\"/__fenvix_marker__/X/0\", F_OK) = -1 ENOENT (No such file or directory)\n",
            "10 access(\"/__fenvix_marker__/B/1\", F_OK) = -1 ENOENT (No such file or directory)\n",
            "10 openat(AT_FDCWD</r>, \"state.txt\", O_WRONLY|O_CREAT|O_TRUNC|O_CLOEXEC, 0666) = 3</r/state.txt>\n",
        ));
        assert!(p.segments[&0].content.contains("/r/state.txt"));
    }

    #[test]
    fn network_and_listeners() {
        let p = log(concat!(
            "10 bind(3<socket:[1]>, {sa_family=AF_INET, sin_port=htons(0), sin_addr=inet_addr(\"127.0.0.1\")}, 16) = 0\n",
            "10 getsockname(3<socket:[1]>, {sa_family=AF_INET, sin_port=htons(39187), sin_addr=inet_addr(\"127.0.0.1\")}, [112 => 16]) = 0\n",
            "10 connect(4<socket:[2]>, {sa_family=AF_INET, sin_port=htons(39187), sin_addr=inet_addr(\"127.0.0.1\")}, 16) = -1 EINPROGRESS (Operation now in progress)\n",
            "10 sendto(4<socket:[3]>, \"x\", 1, 0, {sa_family=AF_INET, sin_port=htons(9), sin_addr=inet_addr(\"192.0.2.1\")}, 16 <unfinished ...>\n",
            "10 <... sendto resumed>)              = 1\n",
            "10 connect(7<socket:[4]>, {sa_family=AF_INET6, sin6_port=htons(443), sin6_flowinfo=htonl(0), inet_pton(AF_INET6, \"::1\", &sin6_addr), sin6_scope_id=0}, 28) = 0\n",
            "10 connect(7<socket:[5]>, {sa_family=AF_UNIX, sun_path=\"/var/run/docker.sock\"}, 24) = 0\n",
            "10 connect(7<socket:[6]>, {sa_family=AF_UNIX, sun_path=\"/var/run/none.sock\"}, 24) = -1 ENOENT (No such file or directory)\n",
        ));
        assert!(p.bound_ports.contains(&39187));
        let net = &p.segments[&-1].net;
        assert!(net.contains(&Addr::Inet("127.0.0.1".into(), 39187)));
        assert!(net.contains(&Addr::Inet("192.0.2.1".into(), 9)));
        assert!(net.contains(&Addr::Inet("::1".into(), 443)));
        assert!(net.contains(&Addr::Unix("/var/run/docker.sock".into())));
        assert!(p.segments[&-1].meta.contains("/var/run/none.sock"));
    }

    #[test]
    fn unescape_works() {
        assert_eq!(unescape(r#"a\"b\\c\x41\101\n"#), "a\"b\\cAA\n");
        assert_eq!(clean("/a/./b/../c"), "/a/c");
    }

    #[test]
    fn padded_return_values_are_parsed() {
        // real lines (R-025b F4b intermittent wrong reuse): strace pads the
        // return value of resumed and short calls to a column
        let p = log(concat!(
            "12185 connect(8<socket:[230505]>, {sa_family=AF_UNIX, sun_path=@\"r25b-service\"}, 15 <unfinished ...>\n",
            "12186 futex(0x1, FUTEX_WAKE_PRIVATE, 1) = 1\n",
            "12185 <... connect resumed>)            = 0\n",
            "12185 fchdir(3</srv/data>)              = 0\n",
            "12185 openat(AT_FDCWD</srv/data>, \"a = b\", O_RDONLY) = 4</srv/data/a = b>\n",
        ));
        assert!(p.segments[&-1].net.contains(&Addr::Unix("@r25b-service".into())));
        assert!(p.segments[&-1].content.contains("/srv/data/a = b"));
        assert_eq!(p.lines, 4);
    }

}
