# Armor

Security platform for startups, a Radiant tool. This repo holds the web app served at https://armor.radiant-iraq.com.

## What is here

- `index.html`: the whole app in one file. Landing page with the attack story, the self-check (domain and message), the loss calculator and pricing, plus the demo console. Arabic by default, with an English switch.
- `CNAME`: tells GitHub Pages to serve the site at armor.radiant-iraq.com.
- `_headers`: security headers. Used if the repo is deployed on Netlify, ignored by GitHub Pages.
- `tests/test-engine.js`: tests for the checker, registry and score logic.

## Status

Prototype. These run for real in the browser: the domain check (it reads SPF and DMARC records through public DNS over HTTPS at dns.google, with cloudflare-dns.com as a fallback), the message checker, the loss calculator, the security score and the registry lookup. The attack story is a staged simulation of an invented shop. Everything in the console is invented sample data. Scanning, alerts and revoking access need a backend that is not built yet.

The Subscribe buttons read `SUBSCRIBE_URL` near the pricing script in `index.html`. While it is empty they show a "soon" note.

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
