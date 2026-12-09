"""Automated event qualification and live registration checks (Python 3.11+ stdlib only).

Owner decision (2026-11-18): there is no per-event human approval gate. An event becomes
publication-eligible only when deterministic rules below pass, including a *current* check of
its primary organizer/registration pages. AI discovery evidence alone never substitutes for a
live primary-source check. Event facts and registration access are assessed independently.
"""
from datetime import datetime, timedelta, timezone
import hashlib
import ipaddress
import socket
import html
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import urllib.error
import urllib.request
from urllib.parse import urljoin, urlsplit

from pipeline import (ROOT, CENTRAL, CORE_CONFLICT_FIELDS, SCHEMA, read, write, dt, url,
                      normalized, validate, editorial_registration_url)

CONFIG_PATH = 'config/qualification.yml'
CHECKS_PATH = 'data/registration-checks.json'
USER_AGENT = 'NextWeekInLD-RegistrationCheck/1.0 (+https://github.com/ebrasher22-creator/ld-virtual-events-roundup)'
MONTHS = ['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august',
          'september', 'october', 'november', 'december']
STOPWORDS = {'the', 'and', 'for', 'with', 'your', 'from', 'into', 'that', 'this', 'what', 'how',
             'are', 'how', 'leader', 'talk', 'webinar', 'session'}
BOT_MARKERS = ('cf-chl', 'just a moment', 'attention required', 'verify you are human',
               'checking your browser', 'captcha', 'vercel security checkpoint', 'access denied')
CANCEL_PATTERN = re.compile(r'\b(event (?:has been |is )?cancel+ed|this (?:event|webinar|session) (?:has been |is )?(?:cancel+ed|postponed)|'
                            r'registration (?:is )?(?:now )?closed|event has ended|no longer available)\b', re.I)
FREE_PATTERN = re.compile(r'\b(free|complimentary|no cost|no charge)\b', re.I)
PRICE_PATTERN = re.compile(r'(US\$|USD\s?|CA\$|\$|€|£)\s?(\d[\d,]*(?:\.\d{2})?)', re.I)


def load_config(root=ROOT):
    path = Path(root) / CONFIG_PATH
    return read(path) if path.is_file() else {}


def load_checks(root=ROOT):
    path = Path(root) / CHECKS_PATH
    return read(path) if path.is_file() else {}


def host(value):
    try:
        return (urlsplit(value).hostname or '').lower().removeprefix('www.')
    except (TypeError, ValueError):
        return ''


def check_key(e):
    """Binds a registration check to the exact facts it confirmed; any change makes it stale."""
    material = {key: e.get(key) for key in SCHEMA['items']['properties']}
    return hashlib.sha256(json.dumps(material, sort_keys=True).encode()).hexdigest()


def primary_hosts(e):
    hosts = {host(e.get(k)) for k in ('event_url', 'registration_url', 'organizer_url') if e.get(k)}
    hosts |= {host(v) for v in e.get('registration_aliases') or []}
    return {h for h in hosts if h}


def primary_evidence(e):
    hosts = primary_hosts(e)
    return [item for item in e.get('evidence') or []
            if any(host(item.get('source_url')) == h or host(item.get('source_url')).endswith('.' + h) for h in hosts)]


def relevance_ok(e, config):
    keywords = [k.casefold() for k in config.get('relevance_keywords', [])]
    if not keywords:
        return True
    text = ' '.join([e.get('title', ''), e.get('summary', ''), *e.get('topics', []), *e.get('audience', [])]).casefold()
    return any(k in text for k in keywords)


def explicit_free(text):
    if re.search(r'\b(?:not|never)\s+free\b', text, re.I):
        return False
    return bool(re.search(r'\b(?:cost|admission|registration)\s*:?\s*\$0(?:\.00)?\s*\(free\)', text, re.I) or re.search(r'\b(free (?:webinar|event|registration|session)|(?:registration|admission|cost|price|webinar)[^.!?\n]{0,40}\bfree|complimentary|no (?:cost|charge))\b', text, re.I))


def pricing_label(e):
    """Never infer free. Free/Paid only with explicit primary-source evidence; otherwise 'Pricing not listed'."""
    excerpts = ' '.join(item.get('excerpt', '') for item in primary_evidence(e))
    if e.get('price_type') == 'free' and explicit_free(excerpts):
        return 'Free'
    if e.get('price_type') == 'paid':
        match = PRICE_PATTERN.search(excerpts)
        if match:
            return f'Paid: {match.group(1).strip()}{match.group(2)}'
        return 'Paid (price on registration page)'
    return 'Pricing not listed'


def publication_price(e, check):
    """Return the display price supported by canonical and current registration evidence."""
    if {'price_type', 'cost'} & set(e.get('conflict_flags') or []):
        return 'Pricing not listed'
    label = pricing_label(e)
    pages = check.get('pages', []) if check.get('classification') == 'confirmed' else []
    if 'registration_access' in check:
        pages = [p for p in pages if p['classification'] == 'confirmed' or
                 (p['classification'] == 'reachable_unconfirmed' and p.get('exact_title'))]
    live_prices = {re.sub(r'\s+', '', value).casefold()
                   for page in pages for value in page.get('published_prices', [])}
    if label == 'Pricing not listed' and e.get('price_type') == 'free' and any(
            page.get('trusted_event_free_label') for page in pages):
        return 'Free'
    if label == 'Free' and not any(page.get('free_confirmed') for page in pages):
        return 'Pricing not listed'
    if label.startswith('Paid:') and re.sub(r'\s+', '', label[5:]).casefold() not in live_prices:
        return 'Pricing not listed'
    if label == 'Paid (price on registration page)' and not live_prices:
        return 'Pricing not listed'
    return label


# ---------------------------------------------------------------- live page checks

def page_text(raw):
    raw = re.sub(r'(?is)<(script|style|noscript)[^>]*>.*?</\1>', ' ', raw)
    return html.unescape(re.sub(r'(?s)<[^>]+>', ' ', raw))


def public_target(target):
    parsed = urlsplit(target)
    if parsed.scheme not in ('http', 'https') or parsed.username or parsed.password or parsed.port not in (None, 80, 443):
        raise ValueError('Only public HTTP(S) destinations allowed')
    addresses = socket.getaddrinfo(parsed.hostname, parsed.port or (443 if parsed.scheme == 'https' else 80))
    if not addresses or any(not ipaddress.ip_address(row[4][0]).is_global for row in addresses):
        raise ValueError('Nonpublic destination blocked')
    return target


class PublicRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        public_target(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(target, timeout=20):
    try:
        public_target(target)
        request = urllib.request.Request(target, headers={'User-Agent': USER_AGENT, 'Accept': 'text/html,application/xhtml+xml'})
        with urllib.request.build_opener(PublicRedirect()).open(request, timeout=timeout) as response:
            body = response.read(3_000_000).decode(response.headers.get_content_charset() or 'utf-8', 'replace')
            return dict(status=response.status, final_url=response.geturl(), body=body, error=None)
    except urllib.error.HTTPError as exc:
        return dict(status=exc.code, final_url=target, body='', error=f'HTTP {exc.code}')
    except ValueError:
        return dict(status=None, final_url=target, body='', error='unsafe_destination')
    except (OSError, UnicodeError) as exc:
        return dict(status=None, final_url=target, body='', error=type(exc).__name__)


def current_claims(e, text):
    """Conservative page-based checks; discovery excerpts cannot supply missing live facts."""
    from zoneinfo import ZoneInfo
    moment = dt(e['start_datetime']).astimezone(ZoneInfo(e['timezone']))
    clean = ' '.join(html.unescape(text).casefold().split())
    day = moment.day
    month = MONTHS[moment.month - 1]
    month_pattern = rf'(?:{month}|{month[:3]})\.?'
    date_ok = moment.date().isoformat() in clean or bool(re.search(
        rf'\b(?:{month_pattern}\s+0?{day}(?:st|nd|rd|th)?|0?{day}\s+{month_pattern})[,]?\s+{moment.year}\b', clean))
    hour = moment.hour % 12 or 12
    ampm = 'am' if moment.hour < 12 else 'pm'
    time_ok = bool(re.search(rf'(?<!\d){hour}(?::|\.){moment.minute:02d}\s*{ampm[0]}\.?m\.?\b', clean))
    if moment.minute == 0:
        time_ok |= bool(re.search(rf'(?<![\d:]){hour}\s*{ampm[0]}\.?m\.?\b', clean))
    abbreviation = moment.tzname().casefold()
    generic = {'America/New_York': 'et', 'America/Chicago': 'ct', 'America/Denver': 'mt', 'America/Los_Angeles': 'pt'}.get(e['timezone'])
    zone_ok = any(re.search(r'\b' + re.escape(z) + r'\b', clean) for z in [abbreviation, generic, e['timezone'].casefold()] if z)
    clocks = zoned_times(clean, moment)
    if clocks:
        time_ok = zone_ok = moment in clocks
    iso = moment.isoformat().casefold()
    if iso in clean:
        date_ok = time_ok = zone_ok = True
    return dict(date=bool(date_ok), time=bool(time_ok), timezone=bool(zone_ok),
                virtual=bool(re.search(r'\b(webinar|virtual|online|zoom|webcast)\b', clean)),
                organizer=normalized(e['organizer']) in normalized(text))


ZONE_NAMES = {
    'eastern': 'America/New_York', 'et': 'America/New_York', 'est': 'America/New_York', 'edt': 'America/New_York',
    'central': 'America/Chicago', 'ct': 'America/Chicago', 'cst': 'America/Chicago', 'cdt': 'America/Chicago',
    'mountain': 'America/Denver', 'mt': 'America/Denver', 'mst': 'America/Denver', 'mdt': 'America/Denver',
    'pacific': 'America/Los_Angeles', 'pt': 'America/Los_Angeles', 'pst': 'America/Los_Angeles', 'pdt': 'America/Los_Angeles',
    'cet': 'Europe/Berlin', 'cest': 'Europe/Berlin', 'utc': 'UTC', 'gmt': 'UTC',
}
CLOCK_ZONE = re.compile(
    r'(?<![\d:])(1[0-2]|0?[1-9])(?::([0-5][0-9]))?\s*([ap])\.?m\.?\s*\(?('
    + '|'.join(ZONE_NAMES) + r')\b', re.I)


def zoned_times(text, reference):
    from zoneinfo import ZoneInfo
    clock = r'(?:1[0-2]|0?[1-9])(?::[0-5][0-9])?\s*[ap]\.?m\.?'
    # An explicitly zoned range supplies a zone for the start; the end never confirms it.
    zone = '|'.join(ZONE_NAMES)
    text = re.sub(rf'(?<![\d:])({clock})\s*(?:[-–—]|to)\s*{clock}\s*\(?({zone})\b',
                  r'\1 \2', text, flags=re.I)
    moments = set()
    for hour, minute, meridiem, name in CLOCK_ZONE.findall(text):
        zone = ZoneInfo(ZONE_NAMES[name.casefold()])
        local = reference.astimezone(zone)
        candidate = local.replace(hour=int(hour) % 12 + (12 if meridiem.lower() == 'p' else 0),
                                  minute=int(minute or 0), second=0, microsecond=0)
        if len(name) == 3 and name.casefold() != 'gmt' and candidate.tzname().casefold() != name.casefold():
            continue
        moments.add(candidate)
    return moments


def same_event_name(observed, canonical):
    observed = re.sub(r'\s*\(session \d+ of \d+\)\s*$', '', html.unescape(observed), flags=re.I)
    observed, canonical = normalized(observed), normalized(canonical)
    if observed == canonical:
        return True
    shorter, longer = sorted((observed, canonical), key=len)
    return len(set(shorter.split()) - STOPWORDS) >= 4 and (longer.startswith(shorter + ' ') or longer.endswith(' ' + shorter))


def metadata_objects(raw):
    """Read bounded Schema.org Event and named calendar entries without running scripts."""
    for match in re.finditer(r'<script\b[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', raw, re.I | re.S):
        try:
            value = json.loads(match[1])
        except (ValueError, RecursionError):
            continue
        queue = value if isinstance(value, list) else [value]
        for node in queue[:30]:
            if isinstance(node, dict):
                yield node
                graph = node.get('@graph', [])
                if isinstance(graph, list):
                    yield from (item for item in graph[:80] if isinstance(item, dict))
    for match in re.finditer(r'\{\s*"title"\s*:\s*"(?:[^"\\]|\\.)*"\s*,\s*"start"\s*:\s*"[^"]+"[^{}]{0,400}\}', raw):
        try:
            yield json.loads(match[0])
        except ValueError:
            continue


def metadata_for_event(e, raw):
    nodes = list(metadata_objects(raw))
    organizations = {node['@id']: node.get('name') for node in nodes
                     if isinstance(node.get('@id'), str) and isinstance(node.get('name'), str)}
    matches = []
    for node in nodes:
        if node.get('startDate'):
            types = node.get('@type', [])
            types = [types] if isinstance(types, str) else types
            if not isinstance(types, list) or not any(
                    isinstance(kind, str) and kind.rsplit('/', 1)[-1].endswith('Event') for kind in types):
                continue
        elif node.get('allDay') is True or not node.get('end'):
            continue
        name = node.get('name') if node.get('startDate') else node.get('title')
        start = node.get('startDate') or node.get('start')
        if isinstance(name, str) and isinstance(start, str) and same_event_name(name, e['title']):
            try:
                when = dt(start)
            except (TypeError, ValueError):
                continue
            organizer = node.get('organizer') or {}
            organizer_name = (organizer.get('name') or organizations.get(str(organizer.get('@id', '')))) if isinstance(organizer, dict) else organizer
            location = node.get('location') or {}
            virtual = isinstance(location, dict) and (
                location.get('@type') == 'VirtualLocation' or normalized(str(location.get('name', ''))) == 'virtual')
            matches.append(dict(name=name, start=when, organizer=organizer_name, virtual=virtual,
                                cancelled=str(node.get('eventStatus', '')).rstrip('/').split('/')[-1] in {'EventCancelled', 'EventPostponed'}))
    return matches


def event_scope(e, raw):
    """On multi-item HTML listings, use the unique matching article rather than neighboring events."""
    article_pattern = r'<article\b[^>]*>(.*?)</article>'
    articles = re.findall(article_pattern, raw, re.I | re.S)
    if len(articles) < 2:
        return raw
    title = normalized(e['title'])
    matches = [article for article in articles if title in normalized(page_text(article))]
    if len(matches) == 1:
        return matches[0]
    # Some event detail pages contain related-event cards but keep the primary
    # event outside them. Only use that outer text when its heading names the event.
    outside = re.sub(article_pattern, '', raw, flags=re.I | re.S)
    headings = re.findall(r'<h1\b[^>]*>(.*?)</h1>', outside, re.I | re.S)
    return outside if not matches and any(same_event_name(page_text(heading), e['title']) for heading in headings) else ''



def title_matches(title, text):
    tokens = [t for t in normalized(title).split() if len(t) > 3 and t not in STOPWORDS]
    if not tokens:
        return False
    haystack = ' ' + normalized(text) + ' '
    found = sum((' ' + t + ' ') in haystack for t in tokens)
    return found / len(tokens) >= 0.6


def date_matches(start, text):
    local = dt(start).astimezone(CENTRAL)
    source = dt(start)
    lowered = ' ' + re.sub(r'\s+', ' ', text.casefold()) + ' '
    for moment in {local.date(), source.date()}:
        month = MONTHS[moment.month - 1]
        for name in (month, month[:3]):
            if re.search(rf'\b{name}\.?\s+0?{moment.day}\b', lowered) or re.search(rf'\b0?{moment.day}\s+{name}\b', lowered):
                return True
        if moment.isoformat() in lowered:
            return True
    return False


def classify_page(result, e):
    body = result['body'] or ''
    lowered = body[:200_000].casefold()
    status = result['status']
    page = dict(status=status, final_url=result['final_url'], error=result['error'])
    if result['error'] == 'unsafe_destination':
        page['classification'] = 'unsafe_destination'
    elif status in (401, 403, 429, 503) or (status == 200 and any(m in lowered for m in BOT_MARKERS) and not title_matches(e['title'], page_text(body))):
        page['classification'] = 'inaccessible_bot_or_auth'
    elif status in (404, 410):
        page['classification'] = 'not_found'
    elif status is None or not (200 <= status < 300):
        page['classification'] = 'inaccessible'
    else:
        scoped = event_scope(e, body)
        text = page_text(scoped)
        claims = current_claims(e, text)
        metadata = metadata_for_event(e, body)
        start = dt(e['start_datetime'])
        identity = title_matches(e['title'], text) or bool(metadata)
        if not identity:
            headings = re.findall(r'<(?:h1|title)\b[^>]*>(.*?)</(?:h1|title)>', scoped, re.I | re.S)
            identity = claims['organizer'] and claims['date'] and any(
                same_event_name(page_text(heading), e['title']) for heading in headings)
        if identity:
            for tag in re.findall(r'<time\b[^>]*>', scoped, re.I):
                if not re.search(r'\bitemprop=["\']startDate["\']', tag, re.I):
                    continue
                instant = re.search(r'\bdatetime=["\']([^"\']+)["\']', tag, re.I)
                if instant:
                    try:
                        metadata.append(dict(start=dt(instant[1]), organizer=None, virtual=False, cancelled=False))
                    except (TypeError, ValueError):
                        continue
        matched = [item for item in metadata if item['start'] == start]
        if matched:
            claims.update(date=True, time=True, timezone=True)
            claims['organizer'] |= any(normalized(str(item['organizer'] or '')) == normalized(e['organizer']) for item in matched)
            claims['virtual'] |= any(item['virtual'] for item in matched)
        conflict = None
        if metadata and not matched:
            # A visible schedule and a contradictory official timestamp require reconciliation.
            conflict = 'conflicting_official_schedule' if claims['time'] and claims['timezone'] else 'material_structured_schedule_conflict'
        structured_cancelled = any(item['cancelled'] for item in metadata)
        page.update(title_match=identity, date_match=claims['date'], claims=claims,
                    structured_starts=[item['start'].isoformat() for item in metadata],
                    structured_conflict=conflict, structured_cancelled=structured_cancelled,
                    cancel_signal=structured_cancelled or bool(CANCEL_PATTERN.search(text)))
        if page['cancel_signal']:
            page['classification'] = 'cancel_or_closed_signal'
        elif page['structured_conflict']:
            page['classification'] = page['structured_conflict']
        else:
            page['classification'] = 'confirmed' if page['title_match'] and all(page['claims'].values()) else 'reachable_unconfirmed'
            page['page_sha256'] = hashlib.sha256(body.encode()).hexdigest()
            page['free_confirmed'] = explicit_free(text)
            page['published_prices'] = list(dict.fromkeys(m.group(0) for m in PRICE_PATTERN.finditer(text)))[:20]
    return page


FACTS = ('title', 'organizer', 'date', 'time', 'timezone', 'virtual')
REGISTER_TEXT = re.compile(r'\b(?:register|registration|sign up|reserve|book now|tickets|rsvp)\b', re.I)


def controlled(link, hosts):
    domain = host(link)
    return bool(domain and any(domain == h or domain.endswith('.' + h) for h in hosts))


class PageLinks(HTMLParser):
    def __init__(self, raw, base):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.base = base
        self.anchor = None
        self.feed(raw)

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            href = dict(attrs).get('href')
            self.anchor = (href, []) if href else None

    def handle_data(self, data):
        if self.anchor:
            self.anchor[1].append(data)

    def handle_endtag(self, tag):
        if tag != 'a' or self.anchor is None:
            return
        href, parts = self.anchor
        self.anchor = None
        if href.startswith('#') or len(self.links) >= 400:
            return
        try:
            absolute = urljoin(self.base, href)
            url(absolute)
        except ValueError:
            return
        self.links.append((absolute, ' '.join(parts)))


def page_schedule_conflict(e, text):
    """A labeled date is attributable only on an event-specific, exact-title page."""
    from zoneinfo import ZoneInfo
    date = dt(e['start_datetime']).astimezone(ZoneInfo(e['timezone'])).date()
    month = '|'.join(MONTHS + [month[:3] for month in MONTHS])
    labeled = re.search(
        rf'\b(?:event date|date)\s*:\s*(\d{{4}}-\d{{2}}-\d{{2}}|(?:{month})\.?\s+\d{{1,2}}[,]?\s+\d{{4}})\b',
        text, re.I)
    if labeled:
        value = labeled[1].replace('.', '').replace(',', '')
        for fmt in ('%Y-%m-%d', '%B %d %Y', '%b %d %Y'):
            try:
                if datetime.strptime(value, fmt).date() != date:
                    return 'material_date_conflict'
                break
            except ValueError:
                continue
    starts = re.search(
        r'\b(?:start time|time)\s*:\s*(\d{1,2}(?::\d{2})?\s*[ap]\.?m\.?)(?:\s+(EST|EDT|ET|CST|CDT|CT|MST|MDT|MT|PST|PDT|PT|UTC|GMT)\b)?',
        text, re.I)
    if starts:
        claims = current_claims(e, starts[0])
        if not claims['time'] or (starts[2] and not claims['timezone']):
            return 'material_time_conflict'
    return None


def inspect_live_page(e, fetcher, target, role, trusted_hosts, official_hosts=()):
    result = fetcher(target)
    page = classify_page(result, e)
    page.update(role=role, url=target)
    if not controlled(page['final_url'], trusted_hosts):
        page['classification'] = 'untrusted_redirect'
        return page
    if not result['body'] or not (200 <= (page['status'] or 0) < 300):
        return page
    scoped = event_scope(e, result['body'])
    text = page_text(scoped)
    exact_title = bool(normalized(e['title'])) and normalized(e['title']) in normalized(text)
    page['exact_title'] = exact_title
    headings = re.findall(r'<h1\b[^>]*>(.*?)</h1>', scoped, re.I | re.S)
    official = controlled(page['final_url'], official_hosts) and any(
        normalized(page_text(heading)) == normalized(e['title']) for heading in headings)
    if official and page['classification'] in {'confirmed', 'reachable_unconfirmed'}:
        # The registry establishes publisher identity only on a dedicated matching page.
        page['claims']['organizer'] = True
        domain = host(page['final_url'])
        page['trusted_organizer'] = domain
        # Learning Guild's event header presents the price immediately after
        # the virtual event schedule, as a standalone label.
        if controlled(page['final_url'], {'learningguild.com'}) and re.search(
                r'\bvirtual event\s+\w+\s+\d{1,2}\s*@\s*[^@]{1,80}?\b(?:[ECMP][SD]T|[ECMP]T)\s+free\b',
                ' '.join(text.split()), re.I):
            page['free_confirmed'] = True
            page['trusted_event_free_label'] = True
        if all(page['claims'].values()):
            page['classification'] = 'confirmed'
    page['event_cancelled'] = page.get('structured_cancelled', False) or (exact_title and bool(re.search(
        r'\b(?:this (?:event|webinar|session)|event) (?:has been |is )?cancel+ed\b|\bthis (?:event|webinar|session) has been postponed\b',
        text, re.I)))
    if exact_title:
        conflict = page_schedule_conflict(e, text)
        if conflict:
            page['classification'] = conflict
    links = PageLinks(scoped, page['final_url']).links
    page['registration_links'] = [
        link for link, label in links if REGISTER_TEXT.search(label)
        or url(link) == url(editorial_registration_url(e))
    ][:20]
    page['organizer_links'] = [
        link for link, label in links
        if normalized(e['title']) in normalized(label)
        or re.search(r'\b(events|calendar|webinars)\b', label, re.I)
    ][:20]
    return page


def assess_pages(pages, original):
    conflict = next((page['classification'] for page in pages
                     if page['classification'] in {'material_date_conflict', 'material_time_conflict', 'material_structured_schedule_conflict', 'conflicting_official_schedule'}), None)
    if conflict:
        return dict(classification=conflict, registration_access='unverified', fact_sources={})
    if any(page.get('event_cancelled') for page in pages):
        return dict(classification='event_cancelled', registration_access='unavailable', fact_sources={})
    if any(page['classification'] == 'cancel_or_closed_signal' and page.get('title_match')
           for page in pages):
        return dict(classification='cancel_or_closed_signal', registration_access='unavailable', fact_sources={})
    supportive = [p for p in pages if p['classification'] == 'confirmed'
                  or (p['classification'] == 'reachable_unconfirmed' and p.get('exact_title'))]
    facts = {}
    for p in supportive:
        if p.get('title_match'):
            facts.setdefault('title', p['url'])
        for name, matched in p.get('claims', {}).items():
            if matched:
                facts.setdefault(name, p['url'])
    primary = next(p for p in pages if p['role'] == 'registration')
    access = primary['classification']
    linked = {url(link) for p in supportive if p['role'] in {'event', 'secondary', 'replacement_event'}
              for link in p.get('registration_links', [])}
    destination = None
    usable_link = access in {'inaccessible', 'inaccessible_bot_or_auth'} or (
        access == 'reachable_unconfirmed' and (primary.get('exact_title') or url(primary['final_url']) == url(original)))
    if access == 'confirmed' or (usable_link and url(original) in linked):
        destination = original
        if access != 'confirmed':
            destination = next((link for p in supportive if p.get('trusted_organizer')
                                for link in p.get('registration_links', [])
                                if url(link) == url(original)), original)
    elif access == 'not_found':
        destination = next((p['url'] for p in pages if p['role'] == 'alternative'
                            and p['classification'] in {'confirmed', 'reachable_unconfirmed'}
                            and url(p['url']) in linked
                            and p.get('exact_title')), None)
    if access == 'not_found' and not destination:
        # A current, event-specific landing page with its own registration call to action
        # is a usable route even when its separately inspected form is machine-blocked.
        for page in supportive:
            if page['role'] != 'replacement_event' or page['classification'] != 'confirmed':
                continue
            for form in pages:
                if (form['role'] == 'alternative' and url(form['url']) in {url(link) for link in page.get('registration_links', [])}
                        and form['classification'] in {'inaccessible', 'inaccessible_bot_or_auth', 'reachable_unconfirmed'}
                        and (form['classification'] != 'reachable_unconfirmed' or url(form['final_url']) == url(form['url']))):
                    destination = page['url']
                    break
    complete = all(fact in facts for fact in FACTS)
    classification = ('confirmed' if complete and destination else
                      'registration_not_found' if access == 'not_found' else
                      'registration_unreachable' if access not in {'confirmed', 'reachable_unconfirmed'} else
                      'event_details_unconfirmed')
    return dict(classification=classification, registration_access=access,
                registration_destination=destination, fact_sources=facts, event_facts_confirmed=complete)


def check_event(e, fetcher=fetch, checked_at=None, secondary_limit=3, proposed_event_pages=(), trusted_organizers=None):
    checked_at = checked_at or datetime.now(timezone.utc).isoformat(timespec='seconds')
    registration = editorial_registration_url(e)
    organizer_hosts = {host(e[k]) for k in ('event_url', 'organizer_url') if e.get(k)}
    official_hosts = {domain for domain, name in (trusted_organizers or {}).items()
                      if normalized(e['organizer']) == normalized(name)}
    targets = []
    if url(e['event_url']) != url(registration):
        targets.append(('event', e['event_url']))
    targets.append(('registration', registration))
    pages = [inspect_live_page(e, fetcher, target, role, organizer_hosts | {host(target)}, official_hosts)
             for role, target in targets]
    initial = assess_pages(pages, registration)
    final = initial
    if initial['classification'] not in {'confirmed', 'cancel_or_closed_signal', 'material_date_conflict', 'material_time_conflict', 'material_structured_schedule_conflict', 'conflicting_official_schedule', 'event_cancelled'}:
        # Discovery can nominate an official URL. Only freshly fetched content supplies facts.
        candidates = [(link, 'replacement_event') for link in proposed_event_pages]
        candidates.extend((link, 'secondary') for p in pages if p['role'] == 'event'
                      for link in p.get('organizer_links', []))
        candidates.extend((item['source_url'], 'secondary') for item in primary_evidence(e))
        if e.get('organizer_url'):
            candidates.append((e['organizer_url'], 'secondary'))
        if initial['registration_access'] == 'not_found':
            alternatives = [(link, 'alternative') for p in pages if p['role'] == 'event' and p.get('exact_title')
                            for link in p.get('registration_links', [])]
            candidates = alternatives + candidates
        seen = {url(target) for _, target in targets}
        while candidates:
            link, role = candidates.pop(0)
            if (role != 'alternative' and not controlled(link, organizer_hosts)) or url(link) in seen:
                continue
            if len(pages) - len(targets) >= secondary_limit:
                break
            seen.add(url(link))
            page = inspect_live_page(e, fetcher, link, role, organizer_hosts | {host(link)}, official_hosts)
            pages.append(page)
            if role in {'secondary', 'replacement_event'} and initial['registration_access'] == 'not_found' and page.get('title_match'):
                candidates[0:0] = [(candidate, 'alternative') for candidate in page.get('registration_links', [])]
            final = assess_pages(pages, registration)
            if final['classification'] in {'confirmed', 'cancel_or_closed_signal', 'material_date_conflict', 'material_time_conflict', 'material_structured_schedule_conflict', 'conflicting_official_schedule', 'event_cancelled'}:
                break
    classified = final['classification']
    return dict(event_id=e['event_id'], record_key=check_key(e), checked_at=checked_at, **final,
                initial_classification=initial['classification'],
                verification_status=('verified' if classified == 'confirmed' else
                                     'rejected' if classified in {'material_date_conflict', 'material_time_conflict', 'material_structured_schedule_conflict', 'event_cancelled'} else 'needs_review'),
                official_page_registration_recovery=(
                    classified == 'confirmed' and final['registration_access'] in {'inaccessible', 'inaccessible_bot_or_auth'}
                    and len({*final['fact_sources'].values()} - {registration}) > 0),
                date_confirmed_on_page='date' in final['fact_sources'], pages=pages)


def assessed_check(e, check):
    """Replay archived checks only when the stored observations prove the new rule."""
    if not check or 'registration_access' in check or check.get('classification') == 'confirmed':
        return check or {}
    pages = check.get('pages', [])
    registration = next((p for p in pages if p.get('role') == 'registration'), None)
    if (check.get('classification') == 'event_details_unconfirmed' and registration
            and registration.get('classification') == 'confirmed'
            and registration.get('date_match') and all(registration.get('claims', {}).get(f) for f in FACTS[1:])):
        return dict(check, classification='confirmed', initial_classification=check['classification'],
                    date_confirmed_on_page=True, registration_access='confirmed',
                    registration_destination=editorial_registration_url(e))
    return check


REJECTION_CODES = {'event_started_or_past', 'not_live_virtual_or_hybrid', 'not_professionally_relevant',
                   'registration_check:material_date_conflict', 'registration_check:material_time_conflict', 'registration_check:material_structured_schedule_conflict',
                   'registration_check:event_cancelled'}


def verification_outcome(problems):
    if not problems:
        return 'verified'
    return 'rejected' if REJECTION_CODES.intersection(problems) else 'needs_review'


def registration_destination(e, check):
    return check.get('registration_destination') or editorial_registration_url(e)


def run_checks(root=ROOT, events=None, fetcher=fetch, checked_at=None):
    root = Path(root)
    checks = load_checks(root)
    config = load_config(root)
    limit = min(5, max(0, config.get('secondary_verification_max_pages', 3)))
    for e in events or []:
        checks[e['event_id']] = check_event(e, fetcher, checked_at, limit, config.get('proposed_official_event_pages', {}).get(e['event_id'], []),
                                             config.get('trusted_organizers', {}))
    write(root / CHECKS_PATH, dict(sorted(checks.items())))
    return checks


# ---------------------------------------------------------------- eligibility

def qualification(e, root=ROOT, reference=None, checks=None, config=None):
    """Return (problems, warnings). An event is eligible only when problems is empty."""
    root = Path(root)
    config = load_config(root) if config is None else config
    checks = load_checks(root) if checks is None else checks
    reference = reference or datetime.now(timezone.utc)
    problems, warnings = [], []
    deferred = config.get('deferred_events', {})
    if e.get('event_id') in deferred:
        problems.append('owner_deferred: ' + deferred[e['event_id']])
    try:
        validate({k: v for k, v in e.items() if k in SCHEMA['items']['properties']})
    except (ValueError, KeyError, TypeError) as exc:
        problems.append('invalid_record: ' + str(exc)[:160])
        return problems, warnings
    if e.get('event_format') not in ('virtual', 'hybrid'):
        problems.append('not_live_virtual_or_hybrid')
    if dt(e['start_datetime']) <= reference:
        problems.append('event_started_or_past')
    flags = set(e.get('conflict_flags') or [])
    for flag in sorted(flags & (CORE_CONFLICT_FIELDS - {'price_type', 'cost'})):
        problems.append('unresolved_conflict:' + flag)
    if 'summary' in flags:
        warnings.append('description_variants_between_agents (canonical description used)')
    if not relevance_ok(e, config):
        problems.append('not_professionally_relevant')
    if not primary_evidence(e):
        problems.append('no_primary_source_evidence')
    check = assessed_check(e, checks.get(e['event_id']))
    max_age = timedelta(hours=config.get('registration_check_max_age_hours', 36))
    if not check:
        problems.append('registration_not_checked')
    elif check.get('record_key') != check_key(e):
        problems.append('registration_check_stale_for_current_facts')
    elif dt(check['checked_at']) > reference + timedelta(minutes=5):
        problems.append('registration_check_in_future')
    elif dt(check['checked_at']) < reference - max_age:
        problems.append('registration_check_too_old')
    elif check.get('classification') != 'confirmed':
        problems.append('registration_check:' + check.get('classification', 'unknown'))
    else:
        if 'registration_url' in flags:
            warnings.append('alternate_registration_destination_reported (canonical destination confirmed live)')
        access = check.get('registration_access')
        if access and access != 'confirmed':
            warnings.append('registration_access:' + access)
        if registration_destination(e, check) != editorial_registration_url(e):
            warnings.append('verified_official_registration_alternative')
        if not check.get('date_confirmed_on_page'):
            problems.append('date_not_confirmed_on_current_page')
    if publication_price(e, check or {}) == 'Pricing not listed':
        warnings.append('pricing_not_listed')
        if {'price_type', 'cost'} & flags:
            warnings.append('conflicting_pricing_reports')
        elif pricing_label(e) != 'Pricing not listed':
            warnings.append('canonical_price_not_confirmed_on_current_page')
    return problems, warnings


def eligibility_problem(e, root=ROOT, reference=None, checks=None, config=None):
    problems, _ = qualification(e, root, reference, checks, config)
    return problems[0] if problems else None


def is_eligible(e, root=ROOT, reference=None, checks=None, config=None):
    return eligibility_problem(e, root, reference, checks, config) is None


if __name__ == '__main__':
    import argparse
    from datetime import date
    from pipeline import week, target
    parser = argparse.ArgumentParser(description='Run live registration checks for one roundup week')
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--as-of', type=date.fromisoformat, required=True)
    args = parser.parse_args()
    label = target(args.as_of)
    events = [e for e in read(args.root / 'data/canonical-events.json') if week(dt(e['start_datetime'])) == label]
    results = run_checks(args.root, events)
    for e in events:
        print(results[e['event_id']]['classification'], '-', e['title'])
