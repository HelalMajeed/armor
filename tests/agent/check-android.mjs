// Checks what the Android app sent to the stand-in API from the emulator.
//   node tests/agent/check-android.mjs OUT_DIR
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';

const dir = process.argv[2];
const files = readdirSync(dir).filter((f) => /^report-\d+\.json$/.test(f));
let fails = 0;
const check = (name, ok, detail) => { console.log(`${ok ? 'ok  ' : 'FAIL'} ${name}${ok || detail === undefined ? '' : ': ' + JSON.stringify(detail).slice(0, 500)}`); if (!ok) fails++; };
check('reports arrived (first check and "check now")', files.length >= 2, files);
check('no message was broken JSON', !readdirSync(dir).some((f) => f.startsWith('bad-json')));
const pair = JSON.parse(readFileSync(join(dir, 'pair.json'), 'utf8'));
check('pairing named the phone and its system', pair.os === 'android' && /^Android /.test(pair.os_version) && pair.name.length > 0, pair);
for (const f of files) {
  const { job, report } = JSON.parse(readFileSync(join(dir, f), 'utf8'));
  const c = report.checks;
  if (f === files[0]) console.log(JSON.stringify(report, null, 1).slice(0, 8000));
  check(`${f}: an Android report for its job`, report.os === 'android' && report.v === 1 && /^job_/.test(job), report.os);
  const want = ['system', 'lock', 'devopts', 'apps', 'accessibility', 'admins', 'notifications', 'root', 'vpn', 'network', 'lan'];
  check(`${f}: every check came back or says why not`, want.every((k) => k in c || k in report.skipped), Object.keys(c));
  check(`${f}: patch date`, /^\d{4}-\d{2}-\d{2}$/.test(c.system?.patch ?? ''), c.system);
  check(`${f}: lock is true or false`, typeof c.lock?.secure === 'boolean', c.lock);
  check(`${f}: apps from outside the store is a list`, Array.isArray(c.apps?.sideloaded), c.apps);
  check(`${f}: the emulator's network, its gateway found`, c.lan?.subnet === '10.0.2.0/24' && c.lan.devices.some((d) => d.gateway && d.ip === '10.0.2.2'), c.lan);
}
process.exit(fails ? 1 : 0);
