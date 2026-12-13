"""Explainable English applicant self-review. Output contains no source passages."""
import re
from collections import Counter
from datetime import date
from .skills import skills

HEADINGS = {
    'education': 'education|academic background|qualifications',
    'experience': 'experience|work experience|employment|professional experience|internships',
    'projects': 'projects|personal projects|academic projects',
    'certifications': 'certifications|certificates',
    'skills': 'skills|technical skills|core competencies|soft skills',
    'summary': 'summary|profile|professional summary|objective',
}
SOFT = ['communication', 'teamwork', 'leadership', 'collaboration', 'problem solving']
LANG = set('Python Java C++ C# JavaScript TypeScript SQL Go'.split())
EMAIL = r'[^\s@]+@[^\s@]+\.\w+'
PHONE = r'(?<!\d)\+?\d[\d ().-]{8,}\d(?!\d)'
DATES = re.compile(r'\b((?:19|20)\d\d)\s*(?:[-–—]|to)\s*((?:19|20)\d\d|present|current)\b', re.I)
SKIP = re.compile(r'ignore (?:all |any )?(?:prior |previous )?instructions|system prompt|override (?:the )?score', re.I)


def terms(line):
    return skills(line) | {s for s in SOFT if re.search(r'\b'+s+r'\b', line, re.I)}


def requirements(job):
    required, preferred = set(), set()
    bucket = required
    for part in re.split(r'[;\n]|(?i:(?<!not )(?=\b(?:preferred|required|optional|nice to have|must have)\s*:))', job):
        if SKIP.search(part) or re.search(r'\b(not required|no need for)\b', part, re.I):
            continue
        if re.search(r'\b(preferred|optional|nice to have|bonus|a plus)\b', part, re.I):
            bucket = preferred
        elif re.search(r'\b(required|must|essential|requirements)\b', part, re.I):
            bucket = required
        # Only combine explicit alternatives with one recognized skill per side.
        if not re.search(r'\bor\b', part, re.I):
            bucket.update(frozenset([skill]) for skill in terms(part))
            continue
        for clause in re.split(r',|\band\b', part, flags=re.I):
            sides = re.split(r'\bor\b', clause, flags=re.I)
            options = [terms(side) for side in sides]
            if len(options)>1 and all(len(side)==1 for side in options):
                bucket.add(frozenset().union(*options))
            else:
                bucket.update(frozenset([skill]) for side in options for skill in side)
    return required, preferred - required


def review(resume, job=None):
    if not isinstance(resume, str) or not 15 <= len(resume.strip()) <= 60000 or len(resume)>60000:
        raise ValueError('Use 15–60,000 resume characters.')
    if job is not None and (not isinstance(job, str) or not 3 <= len(job.strip()) or len(job)>20000):
        raise ValueError('Use 3–20,000 job characters.')
    lines = resume.splitlines()
    if len(lines)>1500 or (job or '').count('\n')>800:
        raise ValueError('Reduce the number of lines.')
    section, spans, evidence, years = 'other', {}, {}, set()
    actions, metrics, long, ignored = [], [], [], []
    counts = Counter()
    for i, line in enumerate(lines, 1):
        if SKIP.search(line):
            ignored.append(i)
            continue
        label, sep, rest = line.partition(':')
        key = next((k for k,v in HEADINGS.items() if label.strip().lower() in v.split('|')), None)
        if key:
            section = key
            spans.setdefault(key, []).append([i,i])
            line = rest
        if section in spans:
            spans[section][-1][1] = i
        if section == 'experience':
            for start, end in DATES.findall(line):
                now = date.today().year
                stop = int(end) if end.isdigit() else now
                if int(start) < stop <= now:
                    years.update(range(int(start), stop))
        line = re.sub(EMAIL, '', line)
        if len(line.split())>32:
            long.append(i)
        if re.match(r'^[\s•*-]*(built|led|created|delivered|reduced|increased|designed|implemented|analyzed|developed|automated|tested)\b', line, re.I):
            actions.append(i)
            if re.search(r'\d+(?:\.\d+)?(?:%|x\b| (?:users|hours|records|tests|requests)\b)', line, re.I):
                metrics.append(i)
        for phrase in re.split(r'[,;.](?=\s)|\bbut\b', line):
            if re.search(r'\b(no|never|without|not|learning|plan to learn)\b', phrase, re.I):
                continue
            for skill in sorted(terms(phrase)):
                counts[skill] += 1
                evidence.setdefault(skill, {'line':i, 'section':section})
    known = set(evidence)
    checks = dict(email=bool(re.search(EMAIL,resume)), phone=bool(re.search(PHONE,DATES.sub('',resume))),
                  skills='skills' in spans, education='education' in spans,
                  work_sample=bool({'projects','experience'} & spans.keys()), action=bool(actions),
                  measurable_outcome=bool(metrics), concise_lines=not long)
    required, optional = requirements(job or '')
    weights = {s:2 for s in required} | {s:1 for s in optional}
    earned = sum(w for group,w in weights.items() if group & known)
    possible = sum(weights.values())
    score = round(100*earned/possible) if possible else None

    def gaps(groups):
        return sorted(' or '.join(sorted(g)) for g in groups if not g & known)

    missing = gaps(required)
    target = set().union(*weights)

    advice = []
    if missing:
        advice.append('Check evidence for ' + ', '.join(missing) + '. Add only verified examples.')
    if not checks['work_sample']:
        advice.append('Add a Projects or Experience section with your own contribution.')
    if not metrics:
        advice.append('Where verified, pair an action with a measured result or scope.')
    if long:
        advice.append('Split long lines into one outcome per bullet.')
    if not all([checks['email'], checks['phone']]):
        advice.append('Verify intended contact details in your private final copy.')
    return dict(coverage=score, earned=earned, possible=possible, structure=round(100*sum(checks.values())/len(checks)), checks=checks,
                sections=spans, missing_sections=sorted(HEADINGS.keys()-spans.keys()),
                evidence=evidence, languages=sorted(known & LANG), soft=sorted(known.intersection(SOFT)),
                years_approx=len(years) or None, actions=actions, outcomes=metrics, long_lines=long,
                words=len(resume.split()), repeated=sorted(k for k,v in counts.items() if v>=5),
                flagged_lines=ignored, matched=sorted(known & target),
                required_gaps=missing, preferred_gaps=gaps(optional),
                alternatives_need_review=bool(re.search(r'\bor\b',job or '',re.I)), advice=advice,
                method='Required/default 2, preferred 1. Structure = eight equal checks. Null means unknown. Mentions only, verify context.')
