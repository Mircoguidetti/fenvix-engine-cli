//! The peer of every Unix socket in this network namespace, read from the kernel (sock_diag, `UNIX_DIAG_PEER`: what
//! `ss -xp` prints as the peer). The service guard (`node/src/svcguard.js`) clears a connected, unnamed Unix socket of
//! a test's descendant only when its exact peer end is held inside the test's process tree.

/// `[inode, peer inode, inode, peer inode, ...]` of every Unix socket that has a peer. Empty off Linux or when the
/// kernel refuses the request (the guard then treats every peer as unknown).
#[cfg(target_os = "linux")]
pub fn peers() -> std::io::Result<Vec<u32>> {
    use std::mem::size_of;
    const SOCK_DIAG_BY_FAMILY: u16 = 20;
    const NLM_F_REQUEST: u16 = 0x1;
    const NLM_F_DUMP: u16 = 0x300;
    const NLMSG_ERROR: u16 = 2;
    const NLMSG_DONE: u16 = 3;
    const UDIAG_SHOW_PEER: u32 = 0x4;
    const UNIX_DIAG_PEER: u16 = 2;
    const HDR: usize = 16; // struct nlmsghdr
    const MSG: usize = 16; // struct unix_diag_msg

    unsafe {
        let fd = libc::socket(libc::AF_NETLINK, libc::SOCK_DGRAM | libc::SOCK_CLOEXEC, libc::NETLINK_SOCK_DIAG);
        if fd < 0 {
            return Err(std::io::Error::last_os_error());
        }
        struct Fd(i32);
        impl Drop for Fd {
            fn drop(&mut self) {
                unsafe { libc::close(self.0) };
            }
        }
        let _guard = Fd(fd);
        // nlmsghdr + unix_diag_req {family, protocol, pad, states, ino, show, cookie[2]}
        let mut req = [0u8; HDR + 24];
        req[0..4].copy_from_slice(&((HDR + 24) as u32).to_ne_bytes());
        req[4..6].copy_from_slice(&SOCK_DIAG_BY_FAMILY.to_ne_bytes());
        req[6..8].copy_from_slice(&(NLM_F_REQUEST | NLM_F_DUMP).to_ne_bytes());
        req[8..12].copy_from_slice(&1u32.to_ne_bytes());
        req[HDR] = libc::AF_UNIX as u8;
        req[HDR + 4..HDR + 8].copy_from_slice(&u32::MAX.to_ne_bytes()); // every state
        req[HDR + 12..HDR + 16].copy_from_slice(&UDIAG_SHOW_PEER.to_ne_bytes());
        let mut sa: libc::sockaddr_nl = std::mem::zeroed();
        sa.nl_family = libc::AF_NETLINK as u16;
        let n = libc::sendto(fd, req.as_ptr() as *const _, req.len(), 0, &sa as *const _ as *const libc::sockaddr,
            size_of::<libc::sockaddr_nl>() as u32);
        if n < 0 {
            return Err(std::io::Error::last_os_error());
        }
        let mut out = Vec::new();
        let mut buf = vec![0u8; 1 << 16];
        loop {
            let n = libc::recv(fd, buf.as_mut_ptr() as *mut _, buf.len(), 0);
            if n < 0 {
                let e = std::io::Error::last_os_error();
                if e.kind() == std::io::ErrorKind::Interrupted {
                    continue;
                }
                return Err(e);
            }
            let b = &buf[..n as usize];
            let mut off = 0usize;
            while off + HDR <= b.len() {
                let len = u32::from_ne_bytes(b[off..off + 4].try_into().unwrap()) as usize;
                let ty = u16::from_ne_bytes(b[off + 4..off + 6].try_into().unwrap());
                if len < HDR || off + len > b.len() {
                    return Ok(out);
                }
                if ty == NLMSG_DONE {
                    return Ok(out);
                }
                if ty == NLMSG_ERROR {
                    let code = i32::from_ne_bytes(b[off + HDR..off + HDR + 4].try_into().unwrap());
                    return Err(std::io::Error::from_raw_os_error(-code));
                }
                if ty == SOCK_DIAG_BY_FAMILY && len >= HDR + MSG {
                    let m = &b[off + HDR..off + len];
                    let ino = u32::from_ne_bytes(m[4..8].try_into().unwrap());
                    let mut a = MSG;
                    while a + 4 <= m.len() {
                        let alen = u16::from_ne_bytes(m[a..a + 2].try_into().unwrap()) as usize;
                        let aty = u16::from_ne_bytes(m[a + 2..a + 4].try_into().unwrap());
                        if alen < 4 || a + alen > m.len() {
                            break;
                        }
                        if aty == UNIX_DIAG_PEER && alen >= 8 {
                            let peer = u32::from_ne_bytes(m[a + 4..a + 8].try_into().unwrap());
                            if peer != 0 {
                                out.push(ino);
                                out.push(peer);
                            }
                        }
                        a += (alen + 3) & !3;
                    }
                }
                off += (len + 3) & !3;
            }
        }
    }
}

#[cfg(not(target_os = "linux"))]
pub fn peers() -> std::io::Result<Vec<u32>> {
    Ok(Vec::new())
}
