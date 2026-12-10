"""Create a publication-only copy document from a verified direct handoff."""
from html import escape
from itertools import groupby
from pathlib import Path

from editorial_article import event_block
from pipeline import dt, url


def article_html(package):
    title = escape(package['article_title'])
    parts = [
        '<!doctype html>', '<html lang="en"><meta charset="utf-8">',
        f'<title>{title}</title>', '<body><article>',
        f'<h1>{title}</h1>', paragraph(package['article_summary']),
        paragraph(package['article_opening']),
    ]
    for day, events in groupby(package['input']['events'], key=lambda event: dt(event['start_central']).date()):
        parts.append(f'<h2>{day:%A, %B} {day.day}</h2>')
        for event in events:
            block = event_block(event)
            heading, details = block.split('\n', 1)
            facts, registration = details.rsplit('\n', 1)
            url(registration)
            link = escape(registration)
            parts.extend([f'<h3>{escape(heading)}</h3>', paragraph(facts),
                          f'<p><a href="{link}">{link}</a></p>'])
    parts.extend([paragraph(package['article_closing']), '</article></body></html>'])
    return '\n'.join(parts) + '\n'


def paragraph(text):
    return '<p>' + escape(text).replace('\n', '<br>') + '</p>'


def write_article_copy(package, directory):
    """Call only after retrieve has verified the package and source lineage."""
    html = article_html(package)
    text = '\n\n'.join(package[key] for key in ('article_title', 'article_summary', 'article_body')) + '\n'
    directory = Path(directory)
    directory.mkdir()
    (directory / 'article.html').write_text(html, encoding='utf-8')
    (directory / 'article.txt').write_text(text, encoding='utf-8')
