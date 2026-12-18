# Armor

Security platform for startups, a Radiant tool. This repo holds the web app served at https://armor.radiant-iraq.com.

## What is here

- `index.html`: the whole app in one file. Landing page with the promises, the attack story, how it works, the tools, the self-check (domain and message), the people photo slots, the row of projects by the same team, the loss calculator and pricing, and the FAQ, plus the console. Arabic by default, with an English switch.
- `assets/logos/`: logos for the projects row (FreeZone, OORR AI, PayWell, Quantum Minds, Radiant AI). To change one, replace the file and keep its name.
- `CNAME`: tells GitHub Pages to serve the site at armor.radiant-iraq.com.
- `_headers`: security headers. Used if the repo is deployed on Netlify, ignored by GitHub Pages.
- `tests/test-engine.js`: tests for the checker, registry and score logic.

## The console and the API

The console (`#console`) talks to the Armor API, a separate backend. The page reads the API address from `<meta name="armor-api">` in `index.html`.

- When the API answers and nobody is signed in, the console shows a sign-in screen (phone number and a one-time code), with a link to a labelled example.
- When signed in, every console page shows the business's real data: score, checklist, alerts, site scan, the shield (firewall mode, install code, recent attackers), access list, tripwires and registry entries.
- When the API cannot be reached, the console shows the example with invented data, as before.

On `localhost` the page uses `http://localhost:3100` so the console can be tried against a local API.

## Status

These run in the browser with no backend: the domain check (it reads SPF and DMARC records through public DNS over HTTPS at dns.google, with cloudflare-dns.com as a fallback; a subdomain is checked at its main domain), the message checker and the loss calculator. The attack story is a staged simulation of an invented shop. The console is real when the Armor API is deployed and reachable, and an example with invented data otherwise.

Subscribe and contact buttons open WhatsApp. The number is the `WA` constant in `index.html`, and the prefilled messages are in `WA_MSG` beside it.

Photo and logo slots are marked `class="slot"`. To fill one, put the image in the repo and place an `<img>` inside that `figure`; the dashed placeholder styling turns off by itself.

## Run locally

Open `index.html` in a browser, or run `python3 -m http.server` and visit http://localhost:8000.

## Test

```
node tests/test-engine.js index.html
```

## Deploy

Pushing to `main` updates the site through GitHub Pages (Settings > Pages > Deploy from a branch > `main`, folder `/`).

DNS for radiant-iraq.com needs one record: CNAME `armor` pointing to `helalmajeed.github.io`.

## Before launch

The page is hidden from search engines while it is a demo. To allow indexing, remove the `robots` meta tag in `index.html` and the `X-Robots-Tag` line in `_headers`.
