# Armor

Security platform for startups, a Radiant tool. This repo holds the web app served at https://armor.radiant-iraq.com.

## What is here

- `index.html`: the whole app in one file. Landing page with the promises, the attack story, how it works, the tools, the self-check (domain and message), the people photo slots, the row of projects by the same team, the loss calculator and pricing, and the FAQ, plus the demo console. Arabic by default, with an English switch.
- `assets/logos/`: logos for the projects row (FreeZone, OORR AI, PayWell, Quantum Minds, Radiant AI). To change one, replace the file and keep its name.
- `CNAME`: tells GitHub Pages to serve the site at armor.radiant-iraq.com.
- `_headers`: security headers. Used if the repo is deployed on Netlify, ignored by GitHub Pages.
- `tests/test-engine.js`: tests for the checker, registry and score logic.

## Status

Prototype. These run for real in the browser: the domain check (it reads SPF and DMARC records through public DNS over HTTPS at dns.google, with cloudflare-dns.com as a fallback), the message checker, the loss calculator, the security score and the registry lookup. The attack story is a staged simulation of an invented shop. Everything in the console is invented sample data. Scanning, alerts and revoking access need a backend that is not built yet.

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
