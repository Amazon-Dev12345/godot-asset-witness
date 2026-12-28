"""Standalone, offline HTML view of a witness analysis."""

from html import escape


def _text(value):
    return escape(str(value))


def render(data) -> str:
    """Render the full matrix even when JavaScript is unavailable."""
    summary = data["summary"]
    runs = list(enumerate(data["runs"], 1))
    metrics = "".join(
        f'<div><dt>{label}</dt><dd>{_text(summary[key])}</dd></div>'
        for key, label in (("candidates", "Candidates"), ("attempted", "Load attempted"),
                           ("unobserved", "Unobserved"))
    )
    sources = "".join(
        f'<li><b>Run {n}</b> <code>{_text(path)}</code></li>' for n, path in runs
    ) or "<li>No runs supplied.</li>"
    headers = "".join(f'<th scope="col">Run {n}</th>' for n, _ in runs)
    rows = []
    for asset in data["assets"]:
        status = _text(asset["status"])
        cells = "".join(
            f'<td><span class="{"hit" if count else "zero"}">{_text(count)}</span></td>'
            for count in asset["counts"]
        )
        rows.append(
            f'<tr data-status="{status}"><th scope="row"><code>{_text(asset["path"])}</code></th>'
            f'<td><span class="badge">{status}</span></td>{cells}</tr>'
        )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Godot Asset Witness · Run comparison</title>
<style>{_STYLE}</style>
</head>
<body><main>
<header><strong>Godot Asset Witness</strong> / Analysis report</header>
<h1>Run comparison</h1>
<p>Each cell counts logged load attempts for one asset in one run.
An attempt does not confirm a successful load.</p>
<dl>{metrics}</dl>
<aside><strong>Unobserved does not mean safe to delete.</strong>
These logs may miss other scenes, code paths or platforms. Verify usage before removing assets.</aside>
<details{' open' if len(runs) <= 4 else ''}><summary>Run logs ({len(runs)})</summary><ul>{sources}</ul></details>
<section aria-labelledby="heading">
<h2 id="heading">Asset matrix</h2>
<div id="controls" hidden>
<input type="search" aria-label="Search asset paths" placeholder="Search asset paths">
<select aria-label="Filter by status">
<option value="">All statuses</option>
<option value="load attempted">Load attempted</option>
<option value="unobserved">Unobserved</option>
</select>
<button type="button">Reset</button>
<output aria-live="polite"></output>
</div>
<div class="scroll" tabindex="0" role="region" aria-label="Asset counts by run">
<table aria-label="Load attempts">
<thead><tr><th scope="col">Asset path</th><th scope="col">Status</th>{headers}</tr></thead>
<tbody>{''.join(rows)}</tbody>
</table>
</div>
<p id="empty"{' hidden' if rows else ''}>
{'No matching assets. Reset the filters to see all candidates.' if rows else 'No candidate assets found.'}
</p>
</section>
</main><script>{_SCRIPT}</script></body></html>"""


_STYLE = """
* {box-sizing:border-box}
body {margin:0;background:#faf9f5;color:#232339;font:16px/1.5 system-ui,sans-serif}
main {max-width:1180px;margin:auto;padding:clamp(16px,5vw,60px)}
header,summary {font-size:14px;color:#56566b}
header strong,summary,dd {color:#4540af}
header strong {margin-right:8px}
h1 {font-size:clamp(32px,5vw,56px);letter-spacing:-.05em;margin:28px 0 0}
p {margin:4px 0;color:#555568;max-width:75ch}
dl {display:grid;grid-template-columns:repeat(3,1fr);margin:28px 0 14px;gap:10px}
dl div,section {border:1px solid #e1dfdc;border-radius:16px;background:white}
dl div {padding:clamp(8px,2vw,22px);display:flex;flex-direction:column}
dl div:first-child {background:#443ca4;color:white}
dt {font-weight:600;font-size:clamp(12px,2vw,15px)}
dd {margin:auto 0 0;font-size:clamp(24px,4vw,40px);font-weight:700}
dl div:first-child dd {color:white}
aside {padding:14px 18px;background:#fff0ce;color:#674311;border-radius:12px;font-size:14px}
details {margin:24px 0}
summary,button,select {cursor:pointer;font-weight:600}
ul {padding:0;list-style:none}
li {display:flex;gap:16px;margin:6px 0;font-size:14px}
li b {flex:none}
code {font:14px/1.5 Consolas,monospace;overflow-wrap:anywhere;white-space:pre-wrap}
section {overflow:hidden}
h2 {margin:20px;letter-spacing:-.03em}
#controls:not([hidden]) {display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin:20px}
input,select,button {border:1px solid #cdcadb;background:white;color:inherit;
border-radius:8px;font:inherit;font-size:14px;padding:10px}
input {flex:1;min-width:min(100%,220px)}
button {background:#f0efff;color:#39318d}
button:hover {background:#e2dfff}
output {font-size:13px;color:#555568}
.scroll {overflow:auto;max-height:70vh}
table {border-collapse:separate;border-spacing:0;width:100%;font-size:14px}
td,th {padding:13px 18px;border-top:1px solid #ecebf0;text-align:center;white-space:nowrap}
th:first-child,td:nth-child(2),th:nth-child(2) {text-align:left}
th:first-child {width:100%;min-width:min(50vw,320px);white-space:normal}
thead th {position:sticky;top:0;background:#f4f3fa;color:#50506b}
tbody tr:hover {background:#faf9ff}
.badge,.hit,.zero {display:inline-block;padding:4px 10px;border-radius:6px}
.badge {font-size:13px;background:#f1f0ee;color:#545365}
[data-status="load attempted"] .badge,.hit {background:#e8e6ff;color:#393390}
.hit,.zero {font-variant-numeric:tabular-nums;min-width:40px}
.hit {font-weight:700}
.zero {color:#737286}
#empty {padding:24px}
@media(max-width:540px){td,th {padding:10px 8px}dl {gap:4px}}
@media print {.scroll,section {max-height:none;overflow:visible}#controls {display:none!important}}
"""

_SCRIPT = """
const controls = document.querySelector('#controls');
const search = controls.querySelector('input');
const statusFilter = controls.querySelector('select');
const rows = Array.from(document.querySelectorAll('tbody tr'),
    row => [row, row.querySelector('code').textContent.toLowerCase()]);
function update() {
    const query = search.value.toLowerCase().trim();
    let shown = 0;
    for (const [row, path] of rows) {
        row.hidden = !path.includes(query) ||
            (statusFilter.value !== '' && row.dataset.status !== statusFilter.value);
        if (!row.hidden) shown++;
    }
    controls.querySelector('output').textContent = shown + ' of ' + rows.length;
    document.querySelector('#empty').hidden = shown > 0;
}
if (rows.length) {
    controls.hidden = false;
    search.addEventListener('input', update);
    statusFilter.addEventListener('change', update);
    controls.querySelector('button').addEventListener('click', () => {
        search.value = statusFilter.value = '';
        update();
        search.focus();
    });
    update();
}
"""
