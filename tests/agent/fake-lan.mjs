// Pretend devices on 127.0.0.x for the network check: a camera with Telnet open, an Android phone
// with ADB open, a Dahua recorder, and a router page on 127.0.0.1.
//   node tests/agent/fake-lan.mjs   (needs the administrator for port 80 on Linux)
import { createServer } from 'node:net';

const DEVICES = [['127.0.0.20', 23], ['127.0.0.20', 554], ['127.0.0.20', 80], ['127.0.0.30', 5555], ['127.0.0.40', 37777], ['127.0.0.1', 80]];
let up = 0;
for (const [host, port] of DEVICES) {
  createServer((s) => s.destroy())
    .on('error', (e) => console.error(`could not listen on ${host}:${port}: ${e.message}`))
    .listen(port, host, () => {
      up++;
      if (up === DEVICES.length) console.log('fake devices up');
    });
}
