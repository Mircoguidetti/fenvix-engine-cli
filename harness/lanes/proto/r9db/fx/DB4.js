// DB4 (R9-2 control, later in the same lane), Postgres form: queries again after DB1's connection left a TIME-WAIT socket.
console.log('DB4 ' + require('./pgq.js').read());
