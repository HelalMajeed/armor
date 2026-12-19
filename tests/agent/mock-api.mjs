// A stand-in for Armor's /helper API, for testing the device check in CI on Windows, macOS and Linux.
// It accepts any 8-character code, keeps every report it gets in OUT_DIR, and answers like the real API.
//   node tests/agent/mock-api.mjs PORT OUT_DIR
import { createServer } from 'node:http';
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const [port = '3199', out = 'agent-out'] = process.argv.slice(2);
mkdirSync(out, { recursive: true });
const ALL = {
  windows: ['system', 'updates', 'protection', 'firewall', 'disk', 'accounts', 'remote', 'ports', 'startup', 'browser', 'network', 'lan', 'malware', 'osquery', 'containers', 'server', 'web'],
  mac: ['system', 'updates', 'protection', 'firewall', 'disk', 'accounts', 'remote', 'ports', 'startup', 'browser', 'network', 'lan', 'malware', 'osquery', 'containers', 'server', 'web'],
  linux: ['system', 'updates', 'protection', 'firewall', 'disk', 'accounts', 'remote', 'ports', 'startup', 'browser', 'network', 'lan', 'malware', 'osquery', 'containers', 'server', 'web'],
  android: ['system', 'lock', 'devopts', 'apps', 'accessibility', 'admins', 'notifications', 'root', 'vpn', 'network', 'lan'],
};
const state = { devices: {}, queue: [], reports: 0, byes: 0, polls: 0 };
let n = 0;

const send = (res, status, body) => {
  res.writeHead(status, { 'content-type': 'application/json' });
  res.end(JSON.stringify(body));
};
const tokenOf = (req) => String(req.headers.authorization ?? '').replace(/^Bearer\s+/i, '');

createServer((req, res) => {
  let raw = '';
  req.setEncoding('utf8');
  req.on('data', (d) => (raw += d));
  req.on('end', () => {
    let body = {};
    if (raw) {
      try {
        body = JSON.parse(raw);
      } catch (e) {
        writeFileSync(join(out, `bad-json-${++n}.txt`), raw);
        return send(res, 400, { error: 'bad_json', detail: String(e) });
      }
    }
    const url = req.url ?? '';
    if (req.method === 'POST' && url === '/helper/pair') {
      const code = String(body.code ?? '').toUpperCase().replace(/[^A-Z0-9]/g, '');
      if (code.length !== 8) return send(res, 404, { error: 'bad_code' });
      if (!ALL[body.os]) return send(res, 400, { error: 'bad_request' });
      const token = `tok_${Date.now()}_${++n}_${'x'.repeat(20)}`;
      state.devices[token] = { os: body.os, name: body.name, admin: body.admin, helper: body.helper, os_version: body.os_version };
      writeFileSync(join(out, 'pair.json'), JSON.stringify(body, null, 1));
      return send(res, 201, { device: `dev_${n}`, token, mode: 'once', job: { id: `job_${++n}`, checks: ALL[body.os], scan: false }, every: 1800 });
    }
    if (req.method === 'POST' && url === '/test/queue') {
      state.queue.push({ id: `job_${++n}`, checks: body.checks ?? ['system', 'updates', 'firewall'], scan: false });
      return send(res, 200, { ok: true });
    }
    if (req.method === 'GET' && url === '/test/state') return send(res, 200, state);
    const dev = state.devices[tokenOf(req)];
    if (url.startsWith('/helper/') && !dev) return send(res, 401, { error: 'bad_key' });
    if (req.method === 'POST' && url === '/helper/check') return send(res, 201, { job: { id: `job_${++n}`, checks: ALL[dev.os], scan: false } });
    if (req.method === 'GET' && url === '/helper/job') {
      state.polls++;
      return send(res, 200, { job: state.queue.shift() ?? null, mode: 'watch', every: 1800, latest: '1.0.0' });
    }
    if (req.method === 'POST' && url === '/helper/report') {
      state.reports++;
      writeFileSync(join(out, `report-${state.reports}.json`), JSON.stringify(body, null, 1));
      if (body.report?.os !== dev.os) return send(res, 400, { error: 'wrong_os' });
      return send(res, 200, { ok: true, counts: { danger: 1, warn: 1, info: 0 }, findings: [
        { level: 'danger', title: { ar: 'تجربة "خطيرة"', en: 'A test "serious" finding, with quotes' } },
        { level: 'warn', title: { ar: 'تجربة', en: 'A test finding to fix' } },
      ] });
    }
    if (req.method === 'POST' && url === '/helper/bye') {
      state.byes++;
      delete state.devices[tokenOf(req)];
      return send(res, 200, { ok: true });
    }
    send(res, 404, { error: 'not_found' });
  });
}).listen(Number(port), '127.0.0.1', () => console.log(`mock Armor API on ${port}`));
