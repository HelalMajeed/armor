// Prints the exact command the console shows, for testing it in CI.
//   node tests/agent/console-command.mjs sh|ps1 BASE_URL [--tamper]
// The template and the file hashes are read from index.html, so a stale hash there fails the test.
import { readFileSync } from 'node:fs';

const [kind, url, flag] = process.argv.slice(2);
const html = readFileSync(new URL('../../index.html', import.meta.url), 'utf8');
const m = html.match(/<script type="application\/json" id="agent-commands">([\s\S]*?)<\/script>/);
if (!m) throw new Error('index.html has no agent-commands block');
const t = JSON.parse(m[1]);
const sha = flag === '--tamper' ? '0'.repeat(64) : t.sha[kind];
process.stdout.write(t[kind].replaceAll('{url}', url).replaceAll('{sha}', sha).replaceAll('{code}', 'TEST-CODE').replaceAll('{watch}', '').replaceAll('{sudo}', '') + '\n');
