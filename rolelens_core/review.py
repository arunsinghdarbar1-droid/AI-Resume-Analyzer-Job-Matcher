"""Explainable English applicant self-review. Output contains no source passages."""
import re
from collections import Counter
from datetime import date
from .skills import skills

HEADINGS = {
    'education': 'education|academic background|qualifications|academic qualifications|educational qualifications|education history|academics|academic details|educational background|educational details|academic history',
    'experience': 'experience|work experience|work history|employment history|employment|professional experience|internships',
    'projects': 'projects|personal projects|academic projects',
    'certifications': 'certifications|certificates',
    'skills': 'skills|technical skills|core competencies|soft skills',
    'summary': 'summary|profile|professional summary|objective',
}
SOFT = ['communication', 'teamwork', 'leadership', 'collaboration', 'problem solving']
LANG = set('Python Java C++ C# JavaScript TypeScript SQL Go'.split())
EMAIL = r'(?<![^\s@,;:])[^\s@,;:]{1,128}@[^\s@,;:]{1,253}\.\w{1,64}'
PHONE = r'(?<!\d)\+?\d(?:[ ().-]{0,3}\d){9,14}(?!\d)'
DATES = re.compile(r'\b((?:19|20)\d\d)\s*(?:[-–—]|to)\s*((?:19|20)\d\d|present|current)\b', re.I)
SKIP = re.compile(r'ignore (?:all |any )?(?:prior |previous )?instructions|system prompt|override (?:the )?score', re.I)


def without_contacts(text):
    if '@' not in text and '://' not in text and 'www.' not in text.lower():
        return text
    return re.sub(r'(?i)\b(?:https?://|www\.)\S+|'+EMAIL,' ',text)


def terms(line):
    return skills(line) | {s for s in SOFT if re.search(r'\b'+s+r'\b', line, re.I)}


def requirements(job):
    required, preferred = set(), set()
    bucket = required
    # Split mixed priorities while preserving lists like "Python, SQL preferred".
    job='\n'.join(line for line in without_contacts(job).splitlines() if not SKIP.search(line))
    hard=r'(?:required|essential|mandatory|requirements|must(?:[ -]haves?)?)'
    soft=r'(?:preferred|optional|nice[ -]to[ -]haves?|(?:a )?bonus|a plus)'
    waive=r'(?:not (?:required|mandatory|essential|a must)|no need for)'
    tag=rf'(?:{waive}|{hard}|{soft})'
    # A waiver with an explicit preference still earns optional weight.
    job=re.sub(r'\b'+waive+r'\s*,?\s+but\s+'+soft+r'\b','preferred',job,flags=re.I)
    sep=r'(?:[ \t]*,[ \t]*(?:and |but )?|[ \t]+(?:but|and)[ \t]+)'
    job=re.sub(r'\b('+tag+r')'+sep,r'\1;',job,flags=re.I)
    job=re.sub(r'(\b'+tag+r'[ \t]*:[^;\n.]{1,512}?),[ \t]*(?=[^,;\n.]{1,80}\b'+tag+r'\b)',r'\1;',job,flags=re.I)
    for part in re.split(r'[;\n]|(?<=\.)\s+|(?<!not )(?<!not a )(?=\b'+tag+r'[ \t]*:)',job,flags=re.I):
        if re.search(r'\b'+waive+r'\b|\bno (?:prior )?(?:experience (?:with|in) [^,;]{1,60}|[^,;]{1,60} experience) (?:is )?required\b',part,re.I):
            if re.match(waive+r'\s*:',part,re.I):
                bucket=None
            continue
        if re.search(r'\b'+soft+r'\b', part, re.I):
            bucket = preferred
        elif re.search(r'\b'+hard+r'\b', part, re.I):
            bucket = required
        if bucket is None:
            continue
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


MONTH = r'(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?|0?[1-9]|1[0-2])'
YEAR = r'(?:19|20)\d\d'
PERIOD = re.compile(
    rf'\b({MONTH})[ ./-]+({YEAR})\s*(?:[-–—]|to)\s*(?:({MONTH})[ ./-]+({YEAR})|(present|current))\b', re.I)


def month_id(month, year):
    names = 'jan feb mar apr may jun jul aug sep oct nov dec'.split()
    n = int(month) if month.isdigit() else names.index(month[:3].lower())+1
    return int(year)*12 + n - 1


def iso_ranges(text):
    # Normalize paired month endpoints only. Never truncate a day-level date.
    return re.sub(rf'(?<!\d-)\b({YEAR})-(\d\d)[ \t]*(?:[-–—]|to)[ \t]*(?:({YEAR})-(\d\d)|(present|current))\b(?!-\d)',
                  lambda m: f'{m[2]}/{m[1]} - '+(m[5] or f'{m[4]}/{m[3]}'),text,flags=re.I)


def duration(lines, today=None):
    """Count covered calendar months once, even across overlapping roles."""
    today = today or date.today()
    current = today.year*12 + today.month - 1
    intervals, years, uncertain = [], set(), False
    for line in lines:
        line = iso_ranges(line)
        for m in PERIOD.finditer(line):
            start = month_id(m[1],m[2])
            stop = current if m[5] else month_id(m[3],m[4])
            if start <= stop <= current:
                intervals.append((start,stop+1))
            else:
                uncertain = True
        rest = PERIOD.sub(' ',line)
        if re.search(rf'\b(?:{YEAR}-\d\d|\d\d/{YEAR})\b',rest):
            uncertain = True
        for start,end in DATES.findall(rest):
            stop = int(end) if end.isdigit() else today.year
            if int(start)<stop<=today.year:
                years.update(range(int(start),stop))
            else:
                uncertain = True
    covered, high = 0, 0
    for start,stop in sorted(intervals):
        covered += max(0,stop-max(high,start))
        high = max(high,stop)
    if uncertain or (years and intervals):
        return None, None, 'verify_dates'
    if covered:
        return round(covered/12, 2), covered, 'inclusive_calendar_months'
    return (len(years), None, 'year_estimate') if years else (None,None,'unknown')


INTENT = re.compile(
    r'\b(?:no|never|without|not(?!\s+only\b)|cannot|lack(?:s|ed|ing)?|'
    r"(?:have|has|had|do|does|did|could|is|was|are|were)n['’]t|can['’]t|"
    r'(?<!machine )(?<!deep )learning|'
    r'plan(?:ning)? to learn|want to learn|hoping to learn|interested in)\b', re.I)
POSITIVE = re.compile(r'^\s*(?:i\s+)?(?:built|used|implemented|developed|tested|worked with|proficient in)\b',re.I)


CLAUSE = re.compile(r'[;!?]|[.](?=\s)|\b(?:but|however)\b',re.I)


def evidence_fragments(line):
    """Carry an intent or negation across a comma list until a fresh claim."""
    for clause in CLAUSE.split(line):
        uncertain = False
        for item in clause.split(','):
            if POSITIVE.search(item):
                uncertain = False
            signal = INTENT.search(item)
            if signal:
                # Preserve the confirmed part of "used SQL without Docker".
                if not uncertain:
                    prefix = item[:signal.start()].strip()
                    # A denial may follow the skill itself, as in "Docker not used".
                    if signal.group().lower() == 'without' or re.search(r'\b(?:and|while|also|I|then|using)\s*$', prefix, re.I) or (
                            signal.group().lower() == 'not' and not re.search(r'\b(?:is|was|have|has|did|do|am|are|were)\s*$', prefix, re.I)
                            and not re.match(r'\s+(?:yet |currently )?(?:used|known|learned|familiar|supported|available|a skill)\b', item[signal.end():], re.I)):
                        if prefix:
                            yield prefix
                uncertain = True
            if not uncertain and item.strip():
                yield item.strip()


def claim_lines(lines):
    """Mask explicit training and denial lists without moving source lines."""
    pending=False
    for line in lines:
        item=line.strip(' \t•*-')
        if re.fullmatch(r'(?:(?:currently )?learning|skills to learn|planning to learn|interested in|no (?:prior )?experience (?:in|with))\s*:?',item,re.I):
            pending=True
        elif not item or (pending and re.match(r'(?:(?:technical |core )?skills|projects|personal projects|(?:work )?experience|education|certifications|summary|internships)(?:\s*:|$)|(?:built|developed|implemented|created|used|tested|designed|automated|analyzed|led)\b',item,re.I)):
            pending=False
        yield '' if pending else line


def review(resume, job=None):
    if not isinstance(resume, str) or not 15 <= len(resume.strip()) <= 60000 or len(resume)>60000:
        raise ValueError('Use 15–60,000 resume characters.')
    if job is not None and (not isinstance(job, str) or not 3 <= len(job.strip()) or len(job)>20000):
        raise ValueError('Use 3–20,000 job characters.')
    lines = resume.splitlines()
    if len(lines)>1500 or len((job or '').splitlines())>800:
        raise ValueError('Reduce the number of lines.')
    section, spans, evidence, dates = 'other', {}, {}, []
    actions, metrics, long, ignored = [], [], [], []
    counts = Counter()
    # Keep memoization inside the request to avoid retaining personal data.
    phrase_hits = {}
    for i, line in enumerate(claim_lines(lines), 1):
        if SKIP.search(lines[i-1]):
            ignored.append(i)
            continue
        label, sep, rest = line.partition(':')
        key = next((k for k,v in HEADINGS.items() if label.strip().strip(' #*•–—-\t').lower() in v.split('|')), None)
        if key:
            section = key
            spans.setdefault(key, []).append([i,i])
            line = rest
        if section in spans:
            spans[section][-1][1] = i
        if section == 'experience':
            dates.append(line)
        line = without_contacts(line)
        if len(line.split())>32:
            long.append(i)
        # Credit only the skills and outcomes in the same affirmative clause.
        for clause in CLAUSE.split(line):
            phrases = list(evidence_fragments(clause))
            action = phrases and re.match(r'^[\s•*-]*(built|led|created|delivered|reduced|increased|designed|implemented|analyzed|developed|automated|tested)\b', phrases[0], re.I)
            if action:
                if actions[-1:] != [i]:
                    actions.append(i)
                if re.search(r'\d+(?:\.\d+)?(?:%|x\b| (?:users|hours|records|tests|requests)\b)', ' '.join(phrases), re.I):
                    if metrics[-1:] != [i]:
                        metrics.append(i)
            for phrase in phrases:
                key = phrase
                if key not in phrase_hits:
                    phrase_hits[key] = sorted(terms(phrase))
                for skill in phrase_hits[key]:
                    counts[skill] += 1
                    record = evidence.setdefault(skill, {'line':i, 'section':section})
                    if section in ('experience','projects') and action:
                        record.setdefault('action_line',i)
    years, months, date_basis = duration(dates)
    known = set(evidence)
    checks = dict(email=bool(re.search(EMAIL,resume)), phone=bool(re.search(PHONE,DATES.sub('',PERIOD.sub(' ',iso_ranges(resume))))),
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
                years_approx=years, experience_months=months, date_basis=date_basis, actions=actions, outcomes=metrics, long_lines=long,
                words=len(resume.split()), repeated=sorted(k for k,v in counts.items() if v>=5),
                flagged_lines=ignored, matched=sorted(known & target),
                required_gaps=missing, preferred_gaps=gaps(optional),
                alternatives_need_review=bool(re.search(r'\bor\b',job or '',re.I)), advice=advice,
                method='Required/default 2, preferred 1. Structure = eight equal checks. Null means unknown. Mentions only, verify context.')
