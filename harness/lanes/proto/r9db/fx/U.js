// U (control for patch P1): a server bound and reached inside the same file window, over loopback and over AF_UNIX.
// The patch must leave this file PROVEN.
const net = require('net'), fs = require('fs'), sock = '/tmp/u-' + process.pid + '.sock';
const srv = net.createServer(s => s.end('hi')).listen(4800, '127.0.0.1', () => {
  net.connect(4800, '127.0.0.1').on('data', d => { srv.close();
    const us = net.createServer(s => s.end('hi')).listen(sock, () => {
      net.connect(sock).on('data', e => { us.close(); console.log('U inet=' + d + ' unix=' + e); }); }); }); });
