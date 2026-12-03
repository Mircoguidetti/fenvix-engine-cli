// DB1 (R9-2 control), Postgres form: reads the job's database on 127.0.0.1:$DBSIM (the lane's private server behind the hook's proxy).
console.log('DB1 ' + require('./pgq.js').read());
