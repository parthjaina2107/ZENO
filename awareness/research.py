"""Recurring publication searches. Only explicitly scheduled topics leave the device."""
from datetime import date, datetime, timedelta
import hashlib
import json
import re
import time
from urllib.parse import quote
import uuid

import httpx

import app_access


def research_command(store, text):
    text = text.strip().rstrip('.!?')
    schedule = re.fullmatch(r'research (.{1,160}?) every (\d{1,4}) hours?', text, re.I)
    remove = re.fullmatch(r'stop researching (.{1,160})', text, re.I)
    listing = text.lower() in {'list research watches', 'show research watches'}
    results = text.lower() == 'show research results'
    if not (schedule or remove or listing or results):
        if text.lower().startswith('research ') and ' every ' in text.lower():
            return 'Use “research TOPIC every 24 hours”. Choose 1 to 168 hours.'
        return None
    if not remove and not app_access.allowed('research'):
        return app_access.denial('research')
    with store.connect() as db:
        if remove:
            topic = remove[1].strip()
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT topic,seen FROM research WHERE topic=?', (topic,)).fetchone()
            if row:
                db.executemany('UPDATE events SET announced=1 WHERE id=?',
                               [(publication_id(row['topic'], doi),) for doi in json.loads(row['seen'])])
            count = db.execute('DELETE FROM research WHERE topic=?', (topic,)).rowcount
            return 'Research watch removed.' if count else 'No matching research watch.'
        if schedule:
            hours = int(schedule[2])
            if not 1 <= hours <= 168:
                return 'Choose a research interval from 1 to 168 hours.'
            topic = schedule[1].strip()
            db.execute('''INSERT INTO research(topic,hours,due) VALUES (?,?,0)
                          ON CONFLICT(topic) DO UPDATE SET hours=excluded.hours, due=0, claim=NULL''',
                       (topic, hours))
            return f'I will check Crossref for “{topic}” every {hours} hours while ZENO is running.'
        if listing:
            rows = db.execute('SELECT topic,hours,status,due FROM research ORDER BY topic')
            lines = []
            for row in rows:
                due = datetime.fromtimestamp(row['due']).strftime('%d %b %H:%M') if row['due'] > time.time() else 'next poll'
                lines.append(f'{row["topic"]} — every {row["hours"]}h. {row["status"]}. Next check: {due}.')
            return '\n'.join(lines) or 'No research watches.'
    items = [e for e in store.events(limit=1000) if e['feature'] == 'research']
    return '\n'.join(f'{e["title"]}\n{e["body"]}' for e in items[:10]) or 'No research results from the last 24 hours.'


def publication_id(topic, doi):
    return 'Research:' + hashlib.sha256((topic.casefold() + '\n' + doi).encode()).hexdigest()


def publications(topic):
    today = date.today()
    response = httpx.get('https://api.crossref.org/works', timeout=12, params={
        'query.bibliographic': topic, 'rows': 5, 'select': 'DOI,title',
        'filter': f'from-pub-date:{today - timedelta(days=30)},until-pub-date:{today}',
    })
    response.raise_for_status()
    works = {}
    for item in response.json()['message']['items']:
        doi = item.get('DOI', '')
        titles = item.get('title') or []
        if titles and re.fullmatch(r'10\.\d{4,9}/\S+', doi, re.I):
            works[doi.lower()] = ' '.join(titles[0].split())[:200]
    return works


def poll_research(store):
    """Lease one due watch per poll. A stopped or replaced watch discards late results."""
    if not app_access.allowed('research'):
        return
    now = time.time()
    claim = uuid.uuid4().hex
    with store.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        job = db.execute('SELECT * FROM research WHERE due<=? ORDER BY due,topic LIMIT 1', (now,)).fetchone()
        if job is None:
            return
        db.execute('UPDATE research SET claim=?, due=? WHERE topic=?', (claim, now + 300, job['topic']))
    try:
        works = publications(job['topic'])
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
        with store.connect() as db:
            db.execute("UPDATE research SET claim=NULL,status='Check failed, retry in 15 minutes',due=? WHERE claim=?",
                       (time.time() + 900, claim))
        return
    with store.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        if not app_access.allowed('research') or not db.execute('SELECT 1 FROM research WHERE claim=?', (claim,)).fetchone():
            return
        seen = json.loads(job['seen'])
        for doi, title in works.items():
            if doi in seen:
                continue
            seen.append(doi)
            db.execute('''INSERT OR IGNORE INTO events(id,source,title,body,priority,created,announced,feature)
                          VALUES (?,'Research',?,?,0,?,0,'research')''',
                       (publication_id(job['topic'], doi), f'{job["topic"]} — {title}'[:300],
                        'https://doi.org/' + quote(doi, safe='/'), time.time()))
        status = f'Last check found {len(works)} matching records'
        db.execute('UPDATE research SET claim=NULL, due=?,seen=?,status=? WHERE claim=?',
                   (time.time() + job['hours'] * 3600, json.dumps(seen[-500:]), status, claim))
