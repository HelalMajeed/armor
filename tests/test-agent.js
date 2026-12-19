// The console's command must download exactly the published files: the hashes in index.html must
// match agent/armor.sh and agent/armor.ps1. armor.ps1 must be plain ASCII (Windows PowerShell 5.1
// reads scripts without a BOM as ANSI) and both must keep LF line endings.
//   node tests/test-agent.js [folder]
const fs = require('fs'), path = require('path'), crypto = require('crypto');
const dir = process.argv[2] || path.join(__dirname, '..');
const html = fs.readFileSync(path.join(dir, 'index.html'), 'utf8');
const m = html.match(/<script type="application\/json" id="agent-commands">([\s\S]*?)<\/script>/);
let fails = 0;
const check = (name, ok) => { console.log((ok ? 'ok   ' : 'FAIL ') + name); if (!ok) fails++; };
check('index.html has the command block', !!m);
if (m) {
  const t = JSON.parse(m[1]);
  for (const k of ['sh', 'ps1']) {
    const bytes = fs.readFileSync(path.join(dir, 'agent', 'armor.' + k));
    check(`armor.${k}: the hash in index.html matches the file`, crypto.createHash('sha256').update(bytes).digest('hex') === t.sha[k]);
    check(`armor.${k}: LF line endings`, !bytes.includes(13));
    check(`the ${k} command checks the hash before running`, t[k].includes('{sha}') && t[k].indexOf('{sha}') < t[k].indexOf('{code}'));
  }
  check('armor.ps1 is plain ASCII', ![...fs.readFileSync(path.join(dir, 'agent', 'armor.ps1'))].some((b) => b > 126));
}
process.exit(fails ? 1 : 0);
