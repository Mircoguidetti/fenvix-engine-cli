'use strict';
// light-measure Jest globalSetup wrapper (harness code).
// Passed as --globalSetup=<this file>; the app's own globalSetup path is in
// LM_APP_GLOBAL_SETUP. The app's module is required at this module's top
// level, so it loads under Jest's transform hook as Jest would load it; the
// wrapper then times the app's function, awaits it and writes the
// timestamps to LM_GS_OUT.
const fs = require('node:fs');

function rec(k) {
  if (process.env.LM_GS_OUT) fs.appendFileSync(process.env.LM_GS_OUT, JSON.stringify({ k, t: Date.now() }) + '\n');
}

const appPath = process.env.LM_APP_GLOBAL_SETUP;
// eslint-disable-next-line import/no-dynamic-require
const appMod = appPath ? require(appPath) : null;
const appFn = appMod && (typeof appMod === 'function' ? appMod : (appMod.default || null));

module.exports = async function lightMeasureGlobalSetup(globalConfig, projectConfig) {
  rec('setup_start');
  if (typeof appFn === 'function') await appFn(globalConfig, projectConfig);
  rec('setup_end');
};
