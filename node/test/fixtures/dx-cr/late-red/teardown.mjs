// DX-21: a red teardown in the job: the run is red, plain and under detjs, whatever pass 2 shows
export default function setup() { return () => { throw new Error('teardown fails'); }; }
