"""Write the device-check command templates and the current file hashes into index.html.
   python3 tools/agent_hash.py INDEX_HTML AGENT_DIR"""
import hashlib, json, pathlib, re, sys

index, agent = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
sha = {k: hashlib.sha256((agent / f'armor.{k}').read_bytes()).hexdigest() for k in ('sh', 'ps1')}
block = {
    'sha': sha,
    'sh': 'f=$(mktemp) && curl -fsSL {url}armor.sh -o "$f" && if echo "{sha}  $f" | (sha256sum -c - || shasum -a 256 -c -) >/dev/null 2>&1; then {sudo}bash "$f" {code}{watch}; else echo "Stopped: this is not the file Armor published."; fi; rm -f "$f"',
    'ps1': "$f=\"$env:TEMP\\armor-check.ps1\"; [Net.ServicePointManager]::SecurityProtocol=[Net.ServicePointManager]::SecurityProtocol -bor 3072; Invoke-WebRequest -UseBasicParsing {url}armor.ps1 -OutFile $f; if ((Get-FileHash $f -Algorithm SHA256).Hash -eq '{sha}') { powershell -NoProfile -ExecutionPolicy Bypass -File $f -Code {code}{watch} } else { Write-Host 'Stopped: this is not the file Armor published.' -ForegroundColor Red }; Remove-Item $f -ErrorAction SilentlyContinue",
}
tag = '<script type="application/json" id="agent-commands">' + json.dumps(block, ensure_ascii=True).replace('</', '<\\/') + '</script>'
html = index.read_text()
if 'id="agent-commands"' in html:
    html = re.sub(r'<script type="application/json" id="agent-commands">.*?</script>', lambda m: tag, html, count=1, flags=re.S)
else:
    html = html.replace('<script>\n/* QR Code Generator for JavaScript', tag + '\n<script>\n/* QR Code Generator for JavaScript', 1)
    assert tag in html, 'no place for the block'
index.write_text(html)
print(sha)
