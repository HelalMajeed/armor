// The build name must be the same in three places, or every visitor gets one needless reload:
// index.html (data-build and the footer text) and version.json.
//   node tests/test-build.js [folder]
const fs = require('fs'), path = require('path');
const dir = process.argv[2] || path.join(__dirname, '..');
const html = fs.readFileSync(path.join(dir, 'index.html'), 'utf8');
const m = /id="build"[^>]*data-build="([^"]+)">build ([^<]+)</.exec(html);
const file = JSON.parse(fs.readFileSync(path.join(dir, 'version.json'), 'utf8')).build;
if (!m) { console.error('FAIL: index.html has no build stamp'); process.exit(1); }
if (m[1] !== m[2] || m[1] !== file || !/^[\w.-]{1,40}$/.test(file)) { console.error(`FAIL: build names differ: data-build=${m[1]} footer=${m[2]} version.json=${file}`); process.exit(1); }
console.log('build ' + file + ' matches in all three places');
