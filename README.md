# Armor

Security platform for startups, a Radiant tool. This repo holds the web app served at https://armor.radiant-iraq.com.

## What is here

- `index.html`: the whole app in one file. Landing page, message checker and demo console. Arabic by default, with an English switch.
- `CNAME`: tells GitHub Pages to serve the site at armor.radiant-iraq.com.
- `_headers`: security headers. Used if the repo is deployed on Netlify, ignored by GitHub Pages.
- `tests/test-engine.js`: tests for the checker, registry and score logic.

## Status

Prototype. The message checker, the security score and the registry lookup run for real in the browser. Everything else in the console is invented sample data. Scanning, alerts and revoking access need a backend that is not built yet.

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
