"""Render the profile's public GitHub activity. Run with Python 3.10+ and GH_TOKEN."""

from collections import Counter
from datetime import date, timedelta
from html import escape
import json
from math import sqrt
from os import environ
from pathlib import Path
from urllib.request import Request, urlopen

ACCOUNT = 'SamuelWSGIT'
ROOT = Path(__file__).resolve().parent
VIOLET, CYAN, GREEN, PINK = '#a78bfa', '#22d3ee', '#4ade80', '#f472b6'
MUTED, BRIGHT, SURFACE, BORDER = '#a2a9c3', '#e6e7ee', '#11131b', '#292d41'
LEVELS = ['#22273a', '#524587', '#8761de', '#b197ff', CYAN]
QUERY = """
query profile($login: String!, $cursor: String) {
  user(login: $login) {
    repositories(privacy: PUBLIC, ownerAffiliations: [OWNER], first: 100, after: $cursor) {
      nodes { isFork stargazerCount primaryLanguage { name } }
      pageInfo { endCursor hasNextPage }
    }
    contributionsCollection {
      contributionCalendar {
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""


def fetch():
    repos, cursor = [], None
    while True:
        payload = {'query': QUERY, 'variables': {'login': ACCOUNT, 'cursor': cursor}}
        req = Request('https://api.github.com/graphql', json.dumps(payload).encode(),
                      {'Authorization': 'Bearer ' + environ['GH_TOKEN'],
                       'Content-Type': 'application/json', 'User-Agent': ACCOUNT})
        with urlopen(req, timeout=35) as response:
            result = json.load(response)
        if result.get('errors'):
            raise RuntimeError(result['errors'])
        user = result['data']['user']
        page = user['repositories']
        repos.extend(page['nodes'])
        if not page['pageInfo']['hasNextPage']:
            break
        cursor = page['pageInfo']['endCursor']
    calendar = user['contributionsCollection']['contributionCalendar']
    days = {date.fromisoformat(d['date']): d['contributionCount']
            for w in calendar['weeks'] for d in w['contributionDays']}
    return repos, days


def text(x, y, value, size=13, color=BRIGHT, anchor='start', weight=500, spacing=0):
    return (f'<text x="{x:g}" y="{y:g}" fill="{color}" font-size="{size}" '
            f'font-weight="{weight}" letter-spacing="{spacing}" text-anchor="{anchor}">'
            f'{escape(str(value))}</text>')


def rect(x, y, w, h, fill, radius=3, stroke='none'):
    return (f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" '
            f'rx="{radius}" fill="{fill}" stroke="{stroke}"/>')


def save(lang, key, h, title, parts):
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="880" height="{h}" '
        f'viewBox="0 0 880 {h}" role="img">',
        f'<title>{escape(title)}</title>',
        '<style>text{font-family:Consolas,Menlo,monospace}</style>',
        rect(.5, .5, 879, h-1, SURFACE, 12, BORDER),
        *parts, '</svg>', ''
    ]
    (ROOT / lang / f'{key}.svg').write_text('\n'.join(parts), encoding='utf-8', newline='\n')


def draw(repos, calendar, lang):
    def t(pt, en):
        return pt if lang == 'pt' else en

    end = max(calendar)
    start = end - timedelta(days=364)
    sunday = start - timedelta(days=(start.weekday()+1) % 7)
    dates = [start + timedelta(days=i) for i in range(365)]
    values = [calendar[day] for day in dates]
    total = sum(values)
    active = sum(v > 0 for v in values)
    top = max(max(values), 1)
    streak = longest = 0
    for n in values:
        streak = streak + 1 if n else 0
        longest = max(streak, longest)
    stamp = end.strftime(t('%d/%m/%Y', '%Y-%m-%d'))
    year = t('últimos 365 dias', 'last 365 days')
    own = [r for r in repos if not r['isFork']]
    stats = [
        (len(repos), t('REPOSITÓRIOS', 'REPOSITORIES'), t('públicos', 'public'), VIOLET),
        (sum(r['stargazerCount'] for r in own), t('ESTRELAS', 'STARS'),
         t('sem forks', 'excluding forks'), CYAN),
        (total, t('CONTRIBUIÇÕES', 'CONTRIBUTIONS'), year, GREEN),
        (active, t('DIAS ATIVOS', 'ACTIVE DAYS'), year, PINK)
    ]
    parts = []
    for i, (num, label, note, color) in enumerate(stats):
        x = 110 + i*220
        if i:
            parts.append(rect(x-110, 30, 1, 110, BORDER))
        parts += [rect(x-19, 22, 38, 3, color), text(x, 79, num, 44, color, 'middle', 700),
                  text(x, 108, label, 13, BRIGHT, 'middle', 700, 1.5),
                  text(x, 135, note, 13, MUTED, 'middle')]
    save(lang, 'stats', 164, ' · '.join(f'{n} {k}' for n,k,_,_ in stats), parts)

    counts = Counter(r['primaryLanguage']['name'] for r in own if r['primaryLanguage'])
    ranking = counts.most_common()
    if len(ranking) > 6:
        ranking = ranking[:5] + [(t('Outras','Other'), sum(n for _,n in ranking[5:]))]
    colors = [VIOLET, CYAN, GREEN, PINK, '#fbbf24', '#8999ff']
    title = t('LINGUAGEM PRINCIPAL POR PROJETO', 'PRIMARY LANGUAGE BY PROJECT')
    note = t('repositórios com linguagem detectada · sem forks', 'classified repositories · no forks')
    parts = [text(30, 33, title, 14, VIOLET, weight=700, spacing=1.4),
             text(850, 33, f'{sum(counts.values())} {note}', 12, MUTED, 'end')]
    x = 30
    for i, (name, n) in enumerate(ranking):
        ratio = n/sum(counts.values())
        width = ratio * 820
        point = 30 + 820*i/len(ranking)
        percent = f'{ratio:.1%}'.replace('.', t(',', '.'))
        parts += [rect(x, 56, max(.5, width-2), 15, colors[i], 4),
                  rect(point, 95, 10, 10, colors[i], 5),
                  text(point+17, 105, name, 14, weight=700),
                  text(point+17, 128, percent, 14, MUTED)]
        x += width
    save(lang, 'languages', 151, title, parts)

    months = t('jan fev mar abr mai jun jul ago set out nov dez',
               'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec').split()
    labels = t(['seg', 'qua', 'sex'], ['Mon', 'Wed', 'Fri'])
    for depth in (False, True):
        heading = t('CONTRIBUIÇÕES', 'CONTRIBUTIONS') + (' · 3D' if depth else '')
        parts = [text(30, 32, heading, 14, VIOLET, weight=700, spacing=1.6),
                 text(850, 32, f'{total} · {year} · {stamp}', 13, MUTED, 'end')]
        for j, day in enumerate(dates):
            week, row = divmod((day-sunday).days, 7)
            count = values[j]
            level = 0 if not count else 1 + min(3, int(4*sqrt(count/top)))
            color = LEVELS[level]
            if day.day == 1 and week < 52:
                x1 = 68+week*(13.6 if depth else 14.8)
                parts.append(text(x1, 60, months[day.month-1], 12, MUTED))
            if not depth:
                parts.append(rect(68+week*14.8, 70+row*14, 12, 11.8, color, 2.5))
                continue
            # Two skewed axes project each day onto a common baseline.
            x, y = 55+week*13.55+row*9.8, 184-week*.82+row*10
            h = 2+65*sqrt(count/top)
            parts.append(f'<g transform="translate({x:.2f} {y-h:.2f})" fill="{color}">'
                         f'<path d="M0 0l12 -.75 8.8 9 -12 .75Z"/>'
                         f'<path d="M0 0l8.8 9v{h:.2f}l-8.8 -9Z" opacity=".52"/>'
                         f'<path d="M8.8 9l12 -.75v{h:.2f}l-12 .75Z" opacity=".78"/></g>')
        ly = 278 if depth else 189
        for i, label in enumerate(labels):
            parts.append(text(37+20*i if depth else 53, 203+i*20 if depth else 94+i*28,
                              label, 12, MUTED, 'end'))
        parts.append(text(663, ly, t('menos','less'), 12, MUTED, 'end'))
        parts.extend(rect(674+i*17, ly-10, 13, 12, color) for i,color in enumerate(LEVELS))
        parts.append(text(768, ly, t('mais','more'), 12, MUTED))
        if depth:
            avg = f'{total/max(1,active):.1f}'.replace('.', t(',', '.'))
            parts += [text(30, ly, t('Altura proporcional à raiz do número de contribuições por dia',
                                       'Height scales with the square root of daily contributions'), 12, MUTED),
                      rect(30, 297, 820, 1, BORDER)]
            for i, (metric, label) in enumerate([
                (top if total else 0, t('máximo em um dia','most in one day')),
                (longest, t('dias consecutivos','longest streak in days')),
                (avg, t('média por dia ativo','average per active day'))
            ]):
                x = 160+i*280
                parts += [text(x, 331, metric, 22, colors[i], 'middle', 700),
                          text(x, 352, label, 13, MUTED, 'middle')]
        save(lang, 'skyline' if depth else 'calendar', 375 if depth else 207, heading, parts)


if __name__ == '__main__':
    repositories, days = fetch()
    for locale in ('pt', 'en'):
        draw(repositories, days, locale)
