"""Self-contained printable report. Never render original document passages."""
from html import escape


def render(result):
    def safe(value):
        return escape(str(value), quote=True)

    def items(values, empty):
        return '<ul>'+''.join('<li>'+safe(v)+'</li>' for v in (values or [empty]))+'</ul>'

    def card(label, value, note):
        score = 'N/A' if value is None else f'{value}%'
        return (f'<section><h2>{safe(label)}</h2><strong>{score}</strong>'
                f'<progress aria-label="{safe(label)}" max="100" value="{value or 0}"></progress>'
                f'<p>{safe(note)}</p></section>')

    evidence = []
    for name, detail in sorted(result['evidence'].items()):
        mention = 'Line '+str(detail['line'])+' / '+detail['section']
        action = detail.get('action_line')
        label = 'Line '+str(action) if action else 'Check manually'
        evidence.append('<tr>'+''.join('<td>'+safe(x)+'</td>' for x in
                        (name, mention, label, 'Yes' if name in result['matched'] else '–'))+'</tr>')
    table = ('<table><thead><tr><th>Skill</th><th>First mention</th><th>Action example</th>'
             '<th>Match</th></tr></thead><tbody>'+''.join(evidence)+'</tbody></table>') if evidence else (
                 '<p>No recognized skills. Check the extracted text and vocabulary.</p>')
    flags = [k.replace('_',' ').capitalize() for k,v in result['checks'].items() if not v]
    dates = {'inclusive_calendar_months':f"{result['experience_months']} calendar months, including both endpoints",
             'year_estimate':f"About {result['years_approx']} years from year-only ranges",
             'verify_dates':'Check dates manually. Ranges conflict or mix levels of detail.',
             'unknown':'No supported work date ranges found.'}
    weight = f"{result['earned']} of {result['possible']} weighted points" if result['possible'] else 'No recognized job requirements'
    note = 'Verify alternative requirements in the posting.' if result['alternatives_need_review'] else ''
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline'">
<title>RoleLens | Resume review</title><style>
*{{box-sizing:border-box}}body{{background:#eff4f7;color:#182e40;font:16px/1.5 system-ui;margin:0}}
main{{max-width:910px;margin:auto;padding:clamp(12px,4vw,38px)}}
header,section,article{{border-radius:16px;padding:clamp(14px,3vw,25px);margin-bottom:16px;background:white}}
header{{background:#12354a;color:white}}small{{letter-spacing:2px;color:#8de4cf;font-weight:700}}
h1,h2,p{{margin:0 0 8px}}h1{{font-size:clamp(25px,5vw,37px)}}h2{{font-size:18px}}
strong{{font-size:36px;color:#10675e}}progress{{display:block;width:100%;accent-color:#107b69;margin:6px 0}}
.grid{{display:grid;grid-template-columns:1fr 1fr;gap:16px}}ul{{margin:0;padding-left:18px}}
table{{width:100%;border-collapse:collapse;font-size:14px}}th,td{{text-align:left;padding:9px 5px;border-bottom:1px solid #dce5ed;overflow-wrap:anywhere}}
@media(max-width:600px){{.grid{{display:block}}table{{font-size:12px;table-layout:fixed}}}}
@media print{{body{{background:white;font-size:12px}}main{{padding:0}}header{{background:white;color:#12354a}}section,tr{{break-inside:avoid}}}}
</style></head><body><main>
<header><small>ROLELENS / SELF-REVIEW</small><h1>Resume evidence</h1>
<p>Required skills weigh twice as much as preferred ones. Scores describe wording, not your chances of being hired.</p></header>
<div class="grid">{card('Job coverage',result['coverage'],weight)}{card('Structure',result['structure'],'Eight equally weighted checks')}</div>
<article><h2>Where to start</h2>{items(result['advice'],'Verify each example against the target job.')}<p>{note}</p></article>
<div class="grid"><section><h2>Required or unmarked gaps</h2>{items(result['required_gaps'],'None identified')}</section>
<section><h2>Preferred gaps</h2>{items(result['preferred_gaps'],'None identified')}</section></div>
<article><h2>Evidence by extracted line</h2>{table}<p>An action verb on a project or work line is a clue. Verify context and proficiency yourself.</p></article>
<div class="grid"><section><h2>Work dates</h2><p>{safe(dates[result['date_basis']])}</p><p>Overlaps counted once.</p></section>
<section><h2>Checks to review</h2>{items(flags,'All eight signals detected')}</section></div>
<footer>RoleLens · Arun Singh Panwar · Keep this report private.</footer></main></body></html>"""
