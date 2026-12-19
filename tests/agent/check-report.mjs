// Checks what the device check sent to the mock API.
//   node tests/agent/check-report.mjs OUT_DIR OS [full|quick] [admin|user] [native|nmap]
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';

const [dir, os, kind = 'full', who = 'user', lanTool = 'native'] = process.argv.slice(2);
const files = readdirSync(dir).filter((f) => /^report-\d+\.json$/.test(f)).sort((a, b) => Number(a.match(/\d+/)[0]) - Number(b.match(/\d+/)[0]));
const bad = readdirSync(dir).filter((f) => f.startsWith('bad-json'));
let fails = 0;
const check = (name, ok, detail = '') => {
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${name}${ok || !detail ? '' : `: ${typeof detail === 'string' ? detail : JSON.stringify(detail).slice(0, 600)}`}`);
  if (!ok) fails++;
};
check('every message was valid JSON', bad.length === 0, bad.map((f) => readFileSync(join(dir, f), 'utf8').slice(0, 400)).join('\n'));
check('a report arrived', files.length > 0);
if (!files.length) process.exit(1);
const { job, report } = JSON.parse(readFileSync(join(dir, files.at(-1)), 'utf8'));
const c = report.checks ?? {};
console.log(JSON.stringify(report, null, 1).slice(0, 12000));
console.log('REPORT_JSON ' + JSON.stringify(report));

check('it names its job', typeof job === 'string' && job.startsWith('job_'));
check('helper version and system', report.v === 1 && report.helper === '1.0.0' && report.os === os, report);
check(`admin is reported as ${who}`, report.admin === (who === 'admin'), report.admin);
const want = kind === 'quick' ? ['system', 'updates', 'firewall'] : ['system', 'updates', 'protection', 'firewall', 'disk', 'accounts', 'remote', 'ports', 'startup', 'browser', 'network', 'lan', 'malware', 'osquery', 'containers', 'server', 'web'];
const missing = want.filter((k) => !(k in c));
check('every asked check came back', missing.length === 0, missing);
check('nothing outside the list was sent', Object.keys(c).every((k) => want.includes(k)), Object.keys(c));
check('the system has a name and a host', typeof c.system?.name === 'string' && c.system.name.length > 2 && typeof c.system?.host === 'string' && c.system.host.length > 0, c.system);
check('updates: numbers or null, never text', ['days_since_update', 'pending', 'pending_security'].every((k) => c.updates?.[k] === null || typeof c.updates?.[k] === 'number'), c.updates);
check('firewall: true, false or null', [true, false, null].includes(c.firewall?.on), c.firewall);
if (kind === 'full') {
  check('ports: a list of numbers', Array.isArray(c.ports?.listening) && c.ports.listening.every((p) => Number.isInteger(p.port)), c.ports);
  check('ports: the fake devices listening here were seen', c.ports.listening.some((p) => p.port === 5555 && p.addr === '127.0.0.30'), c.ports.listening.slice(0, 20));
  check('startup: a list', Array.isArray(c.startup?.items), c.startup);
  check('browser: a list', Array.isArray(c.browser?.extensions), c.browser);
  check('network: hosts is a list, the gateway is text', Array.isArray(c.network?.hosts) && typeof c.network?.gateway === 'string', c.network);
  check('accounts: admins is a list', Array.isArray(c.accounts?.admins), c.accounts);
  const lan = c.lan ?? {};
  check(`network devices found with ${lanTool}`, String(lan.tool).startsWith(lanTool), lan.tool);
  check('the subnet is the one asked', lan.subnet === '127.0.0.0/24', lan.subnet);
  const by = Object.fromEntries((lan.devices ?? []).map((d) => [d.ip, d]));
  // Every loopback address answers on the ports the runner itself listens on everywhere (SSH on 22):
  // what an empty address answers is the background, and is left out.
  const base = new Set(by['127.0.0.99']?.ports ?? []);
  console.log('ports every address answers on this runner:', [...base]);
  const ports = (ip) => [...(by[ip]?.ports ?? [])].filter((p) => !base.has(p)).sort((a, b) => a - b);
  check('camera: Telnet, web and video ports', JSON.stringify(ports('127.0.0.20')) === '[23,554,8080]', by['127.0.0.20']);
  check('phone: ADB port', JSON.stringify(ports('127.0.0.30')) === '[5555]', by['127.0.0.30']);
  check('recorder: Dahua port', JSON.stringify(ports('127.0.0.40')) === '[37777]', by['127.0.0.40']);
  check('router: marked as the gateway, with its page', by['127.0.0.1']?.gateway === true && ports('127.0.0.1').includes(8080), by['127.0.0.1']);
  check('this device is marked as itself', by['127.0.0.5']?.self === true, by['127.0.0.5']);
  check('an empty address answers nothing of ours', ![23, 554, 5555, 8080, 37777].some((p) => base.has(p)), by['127.0.0.99']);
  check('malware: a list of threats', Array.isArray(c.malware?.threats), c.malware);
  check('web: a list', Array.isArray(c.web?.suspicious), c.web);
}
check('skipped and tools are objects', report.skipped && typeof report.skipped === 'object' && report.tools && typeof report.tools === 'object');
const size = JSON.stringify(report).length;
check('the report is small enough', size < 600_000, size);
process.exit(fails ? 1 : 0);
