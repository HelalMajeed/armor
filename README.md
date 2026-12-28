# Armor

Security platform for startups, a Radiant tool. This repo holds the web app served at https://armor.radiant-iraq.com.

## What is here

- `index.html`: the whole app in one file: the site, the console, the verified page and the team page. Arabic by default, with an English switch. See "How the site is organized".
- `assets/icon-*.png`, `assets/badge-96.png`: the app icons, drawn from the logo (the A that is a lock).
- `assets/film/`: the pictures of the film. `phone-l.webp` and `phone-r.webp` are renders of a phone of no particular make, turned to the right and to the left; `page.webp` is a screenshot of FreeZone's own Instagram page, as it is; `wall.webp` is a rendered wallpaper.
- `assets/logos/`, `assets/brands/`: the logos under the film. `assets/logos/` holds our own projects, `assets/brands/` the companies and technology we work with. Files have no background and are listed in `belts` in `index.html` as file, width to height, height in the line, and name.
- `CNAME`: tells GitHub Pages to serve the site at armor.radiant-iraq.com.
- `_headers`: security headers. Used if the repo is deployed on Netlify, ignored by GitHub Pages.
- `tests/test-engine.js`: tests for the checker, registry and score logic.
- `tests/test-page.js`: every inside link lands somewhere, ids are used once, everything the script looks up exists, every Arabic line has its English, and no field asks for a password, a key or a card.
- `tests/test-routes.py`: the pages in a real browser (Playwright and Chrome, with a stand-in API): every address, Back and Forward, what a scan says when it found nothing or was cut off, tabs by keyboard, and the phone bar.
- `version.json` and `tests/test-build.js`: the name of the current build, and a test that it matches the page.

## How the site is organized

The site has four pages, so a visitor always knows where they are. One bar at the top (and four places at the bottom of a phone) leads to them; the special order opens from its card on the home page.

| Page | Address | What it is for |
| --- | --- | --- |
| Home | `#` | What Armor is: the film of an attack with and without Armor, the logos, the three cards (a free test, your accounts, a special order), how it works, what Armor guards (by what you own), the three plans, the banner with one box to look for your business, the questions, and three doors ("check", "something happened", "a guard every day"). |
| Checks | `#check`, or one check: `#check-name`, `#check-dom`, `#check-copy`, `#check-dev`, `#check-leak`, `#check-msg` | Every free check in one place, one open at a time. |
| Something happened? | `#help`, or `#help-stolen`, `#help-fake`, `#help-track` | A stolen account, a page that copies you, a case number. |
| Special order | `#deals` | A company with a big project writes to the team, on WhatsApp or by email. |

- The colours mean something: **lime** is check or go, **red** is something happened, **black** is your account. The paper grey is the background everywhere.
- Under the film, two lines of logos move opposite ways, drawn in dots (`belts` in the script): the companies and technology we work with, then what we built. There is no heading on the page; the names are written for screen readers. The lines can be dragged, and stand still when less motion is asked for. Say "trusted by" only over a company that uses Armor and agreed to be named.
- The home page opens with the film (`story` in the script), right under the bar. It is short, so that the logos under it are on the first screen too. Its title is there for screen readers and search only; the small word "simulation" in its corner stays, because it shows a real page being taken. Two phones, one attack each time, without Armor and with it. First a fake support message on FreeZone's page (ours, and a real screenshot), then a fake update on the phone. The phones are pictures, and the screens are ordinary elements laid on them at the angle the phones were rendered at (the two `matrix3d` in the styles). When the page is taken, only what a thief changes is painted over the screenshot. It plays by itself, a click stops it, and it is marked as a simulation. Its times are written once, in seconds, in `lens` (camera and ground) and `cuts` (everything else), and all of it runs on one clock. What the side with Armor shows must stay true to the product: the card shows the message check's own answer, and `tests/test-engine.js` reads the film's two messages and runs them through that check; the device check (Android) finds an app and tells the owner to remove it, and the owner removes it. The film waits for its pictures, for three seconds at most. `story.seek(seconds)` stops on a moment.
- The three cards come right after the logos, and are kept low, so that they are on the first screen of a computer. The three doors ("What do you need right now?") come after the questions.
- The button in the bar says "Get started" and opens the sign-in, which opens an account for a new number. The console keeps its name in the footer, for people who have one.
- **Plans** (`#plans`; the old `#pricing` leads there): Free, Starter and Growth, the three plans the API knows. What each card says follows the limits in the API's `src/config.ts`; change both together. No price is decided yet, so the cards say "price soon" and that all plans are free for now. Subscribe opens WhatsApp with the name of the plan; the team switches it on from the team page.
- The console menu is grouped by what the business owns: overview and security center, your pages, your site, your devices, for technical teams. On a phone it is one button that says where you are.
- Old addresses keep working: `#pagetest` opens the devices check, `#tech` opens what Armor guards, and `?scan=<id>` opens the report. A new part of the site needs an id on the home page, or an entry in `route()`; `node tests/test-page.js` fails on a link that lands nowhere.
- The logo is drawn once, as the symbols `#lg` (the name) and `#mk` (the A) at the top of the body, and used from there. The banner's lock and the shared pictures read the same shapes.
- The banner stands right above the questions. It is made ready when the visitor comes near, and its story begins when a third of it is in sight. It holds one line, one box and the name in the corner, and nothing else to read but one short line under the object. The object (`banner` in the script, WebGL 2, drawn in characters) goes through what Armor guards: a phone, a laptop, a shield in a stream of messages, a server under attack. Then the whole banner goes black with a robot in it, and the lock (the A of the name) snaps shut and brings the lime back. `ACTS` holds the order, the seconds and the words; each line must stay something Armor really does. Nothing flies over the words. While the box is in use, a scan runs or its answer is on the screen, only the lock is there: it turns while a scan runs, opens in red on a serious finding, and snaps shut when all is well. Without WebGL 2 the plain logo stands there, and with less motion asked for one still picture is drawn.

## Releases

A browser can keep showing an old copy of the page for up to ten minutes after a release. So the page asks `version.json` (never from the cache) which build is current and, when that is not the build it carries, loads a fresh copy once.

For every release, change the build name in two places in the same commit: the `data-build` and text of the `#build` line in the footer of `index.html`, and `version.json`. Then run `node tests/test-build.js`. The footer of the live page shows which build a visitor has.

## The console and the API

The console (`#console`) talks to the Armor API, a separate backend. The page reads the API address from `<meta name="armor-api">` in `index.html`.

- When the API answers and nobody is signed in, the console shows a sign-in screen (phone number and a one-time code), with a link to a labelled example.
- When signed in, every console page shows the business's real data: score, checklist, alerts, site scan, the shield (firewall mode, install code, recent attackers), access list, tripwires and registry entries.
- When the API cannot be reached, the console shows the example with invented data, as before.

On `localhost` the page uses `http://localhost:3100` so the console can be tried against a local API.

## The deep scan and test requests

In the console, each site whose ownership is proved has two more parts:

- **Deep scan**: starts a scan with the open-source Nuclei engine on the server (safe checks only) and shows what it found, most serious first. The block only appears when the API says the deep scan is set up. A scan that did not run is shown as "no result", and a scan that found nothing says "these checks found nothing", never "secure". Text from the scanner is always shown as text.
- **Subdomains and open ports** (under the deep scan's result): when the server has subfinder and Nmap installed, the same scan also lists names under the site that public records know (flagging ones that point at a closed outside account, show an inside address, or read like a test copy), and the ports of the site's server that answer (databases and control panels first). Each part states whether it ran: "not included in this scan", "did not run, so it has no result", or, for a site behind Cloudflare, why the ports were not checked. A part that did not run must never be drawn as "nothing found".
- **Request an ethical hacking test**: a short form (name, what to test, a tick that the owner allows it) that opens a case for the Armor team. It says plainly that a request is not a test. Never add a field that could take a password or a code.

## The start, alerts on the phone and the weekly summary

- **From a free check to an account**: "Let Armor watch you every day" under a name report opens the sign-in and takes the report along (`keepScan`, this browser tab only, forgotten on sign-out). The sign-in says that the check is kept, what comes next in three lines, and shows one alert marked as an example.
- **The start** (`liveBegin`): a new account sees one question at a time and nothing else: the business name, then the pages and the site to watch (found by the name scan, or added by hand), then alerts on this device. A free check is not scanned twice. "Skip it all" or the last button ends it on that browser. An account that already has a page, a site, an alert, a person or an email never has it hidden behind the start. A page added this way waits for the team to confirm it.
- **What Armor watches** (`liveGuard`, first on the overview): each page and site with its true state, where alerts go, and the one thing each still waits for. A page is called watched only once it is confirmed. The daily look for copycats covers the platforms that answer an outside question, which Instagram and Facebook do not, so the text says "on the platforms that allow it".
- **The score** says "Not measured yet" until something was measured: that is not a zero. The next step can be ticked where it is read; how to do each one is in `HOW`.
- **Proving a site**: the first button sends the steps on WhatsApp to whoever built the site (`proofMsg`; the code in it is public once used). The three technical ways are folded under it.
- **Alerts on this device**: the overview's alerts panel says how alerts reach the owner (WhatsApp, this device) and offers "Turn on alerts on this device" and "Send me a test alert". `sw.js` (at the site root, so it can show alerts for the whole site) only shows pushed alerts, opens Armor's own pages when one is tapped, and takes a message sent from the phone's Share menu (below); it caches no page. `manifest.webmanifest` and the icons in `assets/` let the site be added to a phone's home screen, which an iPhone needs before it allows alerts.
- **The team page** has "Alert this device" for new cases and pages waiting to be confirmed.
- **Your week**: a preview of this week's summary and a box to stop it.

## The chatbot test, the code scan and monitoring

- **Chatbot test** (under each proved site, beside the deep scan): the owner gives their chatbot's address on that site, can check it with "Try one message", ticks that they allow it, and Armor sends 18 fixed test messages. The result lists what the bot failed, serious first, with the fix and, folded away, the message and the answer. Answers are always shown as text. Answers nobody judged are listed as "not judged", never as passed. There must never be a field for a key, a header or a password.
- **Code scan** (`#code`): the owner makes a code key (shown once), adds it to GitHub as the secret `ARMOR_CODE_KEY`, and adds the workflow file shown on the page. Reports then appear per repository: keys or passwords written in the code (file and line, never the value), holes in libraries with the version that fixes each, and risky settings.
- **Monitoring** (`#monitor`): one command per system (Ubuntu or Debian, CentOS or Fedora, Windows) sets up a Wazuh agent that names itself. A new machine waits for the owner to choose "Ours" or "Not ours"; then its status and the latest serious alerts show here. When the API has no monitoring server set up, the tab says so plainly.

The console reads the code scan and monitoring only when their tab is open, and a chatbot test's progress only on the overview, because it polls every few seconds while something runs and the API limits requests per address.

## The three cards (`#paths`) and the special order (`#deals`)

Three cards right under the logos, from one side of the page to the other: **test your project for free** (`#check-name`), **secure your accounts** (`#console`) and **special order for big projects** (`#deals`). The whole card is the link. A click leaves the card's own address in the history, so Back returns to it.

- The picture fills its card, and a small title and button stand in its lower left corner, in both languages, where they hide nothing. No panels. The photos in `assets/home/` are cropped only, and free for a commercial site: `project.webp` is by @mattyfours (https://unsplash.com/photos/5NM32v14n6M) and `accounts.webp` by Ingmar (https://unsplash.com/photos/R7DxWw7FyH8), both under the Unsplash License; `deal.webp` is by Kampus Production (https://www.pexels.com/photo/businessmen-shaking-hands-8428084/), under the Pexels License.
- Before a photo goes on the site, make sure that we may use it, and that no one else's phone number can be read in it.
- `#deals`: what to protect, how many, the company's name and a note. They make a message to the team, shown before it is sent, on WhatsApp or by email (armor@radiant-iraq.com). The page sends nothing to the server and keeps nothing. Windows drops a mail link of about 2000 characters without a word, and an Arabic letter takes six of them, so a long note is shortened in the email only, and the page says so; the whole message can be copied.

## Scan from the top, pictures to share, report kit

- **Scan from the top**: when the API is reachable, the hero has a box for the business name. It runs the name scan and shows the live log right there, then the verdict and three numbers, the worst copycat with "Report it, step by step", the full report first, then "Let Armor watch you every day" and a card to share. When no page or site is confirmed as the business's own it says so, says that this does not mean the business is safe, names what was not looked at, and offers another try. The hero and the full report read a scan the same way (`nsSay`). With no API a button to the checks takes the place of the box.
- **Pictures** are drawn in the browser (canvas) and offered through the phone's share sheet, or as a download where the browser cannot share files. Nothing is uploaded. The QR codes use qrcode-generator 1.4.4 (MIT), inlined in its own `<script>`. There are four: the security card (1080 by 1350, QR opens `#check`), the copycat warning story and the stolen-account warning story (1080 by 1920), and the trust badge as a story sticker or a square shop sign (QR opens the verified page `?v=<slug>`).
- **Report kit** (on a copycat in the name report and in the console's copycat list): it says first what Armor gives (the official steps, a ready report text and a warning picture) and that the platform decides on the removal and carries it out; then: screenshot it first; the platform's own report steps with the official link (Instagram's impersonation form, Telegram's @NoToScam, YouTube's impersonation policy) and a ready report text to copy; a warning story for followers; and, outside the console, "Send it to the Armor team". The report text includes the verified page when the business has one.
- **Trust badge**: under the verified link in the console, once the link is confirmed.
- **Hacked**: "Something happened?" is always in reach: marked red in the top bar, one of the three doors on the home page, and a red place in the bar at the bottom of a phone. The stolen-account rescue can make the warning story, with an optional backup account.

## The device check (Devices tab)

- **Computers** (`#devices`): the owner picks Windows, Mac or Linux, "check now" or "check now and every day", and on Mac and Linux an optional full check (sudo). The console shows one command. It downloads `agent/armor.ps1` or `agent/armor.sh`, compares the file's SHA-256 with the hash in the page's `agent-commands` block, and only then runs it with a pairing code (30 minutes, used once). A changed file prints "Stopped: this is not the file Armor published." and runs nothing.
- **Android**: the app (`android/`, built and published as `armor.apk` by `.github/workflows/android.yml`) and a code typed into it, or "Open in the Armor app" on the same phone (`armor://pair?code=...`). The app checks the phone and the Wi-Fi and checks again every day.
- **iPhone**: iOS lets no app check other apps or the network, so the tab gives eight steps to do by hand, ticked in this browser only.
- The result opens by itself when the check arrives: findings worst first with fixes, the devices on the network (maker, what it is, open ports by name), what the check used, and earlier checks. "Your network" keeps every device seen, with names the owner gives them. A device checked once leaves nothing behind; "Check it again" makes a new command for the same device. "Remove" stops its key at once.
- **Never** a field for a password: on Mac and Linux, sudo asks for the computer's own password, in the terminal. Armor never sends commands by message, and the console says so beside every command.
- After changing either script, run `python3 tests/agent/update-hash.py index.html agent`; `node tests/test-agent.js` fails until the hashes match. `.gitattributes` keeps the scripts byte-for-byte (no CRLF on Windows checkouts).
- `.github/workflows/agent.yml` runs both scripts for real on Windows (PowerShell 5.1 and 7), macOS (bash 3.2) and Linux, as a normal user and as administrator, watching with the system's scheduler and removed again, and the console's exact command with its hash check, against a stand-in API (`tests/agent/mock-api.mjs`) and pretend devices on 127.0.0.x (`tests/agent/fake-lan.mjs`). The network check is pointed at loopback there, never the runner's real network.
- The team page lists every tool from the plan and where it runs: in Armor now, in the device check, waiting for its server, next, team only with written permission, paid (waiting for a decision), covered by another tool, or not included.

## The name scan and the guided rescue

- **By name** (the first check, `#check` or `#check-name`): one box for a business name, a page or a site. It starts `POST /api/namescan`, shows the API's log line by line while it works, then the report: where the business was found, what needs attention worst first with the fix, Instagram names to open by hand, and what could not be seen. The address becomes `?scan=<id>#check`, so the report can be shared or reopened for thirty days. "Report it" on a copycat fills in the fake-page form. A part that was not looked at must never read as "nothing found".
- **Stolen account** (`#help`): pick the platform (Instagram, Facebook, TikTok, WhatsApp, Telegram, Gmail) and whether you can still get in. Locked out: the platform's official steps one at a time, each answered "it worked" or "it did not work"; when every step fails, the case form opens with what to have ready. Back in, or still in: a lock-down checklist. With a case open, each answer goes to the team (`POST /api/help/case/progress`), and "My case" can carry on where the owner stopped. The steps come from each platform's help pages; check them again when a platform changes its flow.

## The page tests

Three of the checks (`#check-leak`, `#check-dev`, `#check-copy`) also talk to the Armor API, and need no sign-in:

- **Leaks** ("Is my email leaked?"; off for now: the tab shows only while the API says the test is on, which needs `LEAK_API_KEY` there; the console's leak watch says it is temporarily unavailable): the visitor types an email address; the API asks a public breach database and the page shows which leaks held it and whether a password leaked. The database is not named to visitors.
- **An email address typed into the domain check** (`#check-dom`, "Fake email in my name"): the address of a mail provider such as Gmail is never judged as if the visitor owned gmail.com, and nothing is asked anywhere. The page says so and offers the leak check for that same address, one tap away, when it is on (`MAILBOX`, `#dom-mail`).
- **Devices**: the visitor uploads a screenshot of their own "where you're logged in" screen. The page shrinks it to a JPEG under 900 KB in the browser, the API has an AI model read it, and the page lists the devices and marks the ones worth a look.
- **Copycats**: the visitor types a page name; the page shows look-alike names found taken on TikTok, Telegram, YouTube, Snapchat or Linktree (each only when that platform answered the server clearly; otherwise it is named as not checked) or known to Armor's registry, and a list of names to open on Instagram, which no outside tool can search.

Nothing typed or uploaded in these tests is saved in the page. When the API cannot be reached each test says so; there is no example data for them.

## Help, the verified page and the team page

- **Help** (`#help`): for a stolen page, the visitor picks the platform and answers two questions and gets that platform's official recovery steps at once, with no network needed. Sending the form opens a case with the Armor team and gives a case number and a WhatsApp button. For a fake page, the visitor gets the steps to report it, a ready text to paste, and a case. "My case" shows a case's status by its number.
- **Verified page**: opening the site with `?v=name` shows a business's verified pages and numbers and lets a visitor check the name of the page they came from. The business claims its link in the console under the registry page.
- **Team page** (`#team`): asks for the API's admin token, keeps it in memory only, and lists open cases, names waiting for verification and scam reports.

The recovery and reporting steps follow the platforms' own help pages as of December 2026. Never add a field that could take a password or a code.

## The message check (`#check-msg`)

One box, one button, one answer: how dangerous, which trick it is, how that trick works, and what to do about that trick. The proof is folded away under "How we know". A line under the three cards on the home page leads here.

- **The engine** (between `ENGINE-START` and `ENGINE-END` in `index.html`) is shared with the WhatsApp and Telegram bots: the API holds a copy in `assets/scam-engine.cjs`. Change it here first, then copy it there. `KINDS` holds the tricks, each with its name, how it works and its steps, in both languages. `STORY` recognises known stories. `ASKS` and `SIGNS` read a new story by what it asks for (a code, a card, an ID, control of the phone, money) and by what an honest request rarely needs (do not call, pay first, another person's number, a threat).
- **Finding nothing is never called safe.** When a message asks for something but nothing else is found, the answer is "We are not sure. The message asks for money", with the advice to call the person on a number already known. For Kurdish the page says that it understands only a little.
- **How good it is**: it was measured on invented messages only. On 50 scams and 50 honest messages written by somebody who had not seen the rules, it warned about 37 scams, said "not sure, it asks for money" about 6 more, and wrongly warned about 1 honest message; the version before it warned about 11. The misses were then used to improve it, so that set no longer says anything about new messages. Real messages will differ. New rules need fresh messages, never the ones they were written from.
- **Privacy**: the check runs in the browser. The message is in no address and in no request, except the AI second reading, which the page announces when it is on. "Warn others" sends the trick and the advice, never the message, and is not offered for blackmail. "Wrong answer? Send us the message" opens WhatsApp with the message in it, codes covered, for the person to send or not.
- **The phone's Share menu**: `share_target` in `manifest.webmanifest` lets Armor appear there once it is added to an Android phone (iPhones do not offer this to websites). The phone posts the text or picture to `/share`; `sw.js` answers on the phone, keeps it for the moment the page needs to open, and the page deletes it on reading. A picture is not uploaded until the person taps to have it read. Leftovers are deleted on the next visit, and nothing older than five minutes is shown. If the site's data was cleared and Armor was not opened since, `sw.js` is gone and the post reaches the web host, which refuses it. `sw.js` is registered when Armor is added to the phone or opened from there, or when alerts are turned on, never on a plain visit.

## Status

The page tests need the Armor API. These run in the browser with no backend: the domain check (it reads SPF and DMARC records through public DNS over HTTPS at dns.google, with cloudflare-dns.com as a fallback; a subdomain is checked at its main domain) and the message checker. The film is a staged simulation on FreeZone's page, which is ours. The console is real when the Armor API is deployed and reachable, and an example with invented data otherwise.

Subscribe and contact buttons open WhatsApp. The number is the `WA` constant in `index.html`, and the prefilled messages are in `WA_MSG` beside it.

Photo and logo slots are marked `class="slot"`. To fill one, put the image in the repo and place an `<img>` inside that `figure`; the dashed placeholder styling turns off by itself.

## Run locally

Open `index.html` in a browser, or run `python3 -m http.server` and visit http://localhost:8000.

## Test

```
node tests/test-engine.js index.html
node tests/test-build.js
node tests/test-page.js
node tests/test-agent.js
python3 tests/test-routes.py
```

`test-routes.py` needs `pip install playwright` and Chrome; the others need only Node. The device check and the Android app are tested in GitHub Actions (`.github/workflows/agent.yml`, `.github/workflows/android.yml`).

## Deploy

Pushing to `main` updates the site through GitHub Pages (Settings > Pages > Deploy from a branch > `main`, folder `/`).

DNS for radiant-iraq.com needs one record: CNAME `armor` pointing to `helalmajeed.github.io`.

## Before launch

The page is hidden from search engines while it is a demo. To allow indexing, remove the `robots` meta tag in `index.html` and the `X-Robots-Tag` line in `_headers`.

The steps shown for finding the devices screen (Instagram, Facebook, TikTok) follow the apps' English help pages. The Arabic menu names are a translation and were not checked against the Arabic apps.
