# Anime scout crunch: which shows, characters, sounds, lengths and formats are beating their own account's median right now.
# usage: python3 -I research/scripts/anime_scout.py PULLDIR [--days 30] [--sheet OUT.jpg] [--csv OUT.csv] > anime/scout-tables.md
#        python3 -I research/scripts/anime_scout.py --list duskism   (active watchlist handles of one group)
# PULLDIR holds <handle>.json files from scout_pull.py. Groups come from anime/scout-watchlist.csv ('for' column).
# x = views / median views of that account's posts older than 24 h in the pull (the recent baseline, not all-time).
# Network: only --sheet, which downloads other accounts' cover images (grid covers are allowed, rule 3). It never opens
# /video/<id> pages or video files, and it stops fetching covers at the first 403/429 (rule 4).
import csv, json, os, re, statistics, sys, datetime as dt, urllib.request, urllib.error, io
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0 Safari/537.36'
OURS = ['duskism', 'lostmycheck', 'stayvyxed']
GENERIC = set('''anime animeedit animeedits edit edits amv amvs fyp fypシ fypage foryou foryoupage foryourpage fy viral trending
jugg juggedit juggedits stretched stretch stretchtok strechtok stretchedanime animetiktok animes otaku manga animeboy animegirl
4k 4kanime aesthetic aestheticedit capcut xyzbca relatable relatableanime animequotes quotes loopvember26 loopvember animeamv
animefyp tiktok creatorsearchinsights ae aftereffects alightmotion smooth clips cc qc blowthisup explore explorepage animeclips
animescenes animemoments animerecommendations recommendations animeedits4k edit4k editanime animelover animefan weeb sad
romance animeromance couple animecouple shoujo shojo husbando waifu foryoupageofficiall fy‌p fypp foryoupageシ
animecommunity romanceanime foruyou realqoutes peak kawaii weebs animememes memes'''.split())

args = sys.argv[1:]
if args and args[0] == '--list':  # print the active handles of one group, for scout_pull.py: --list duskism
    with open(os.path.join(ROOT, 'anime', 'scout-watchlist.csv'), encoding='utf-8-sig') as f:
        print(' '.join(r['handle'] for r in csv.DictReader(f) if r['for'] == args[1] and not r['lane'].startswith('drop')))
    sys.exit()
opt = lambda k, d=None: args[args.index(k) + 1] if k in args else d
PULL = args[0]
DAYS = int(opt('--days', 30))
now = dt.datetime.now(dt.timezone.utc)
since = now - dt.timedelta(days=DAYS)

def read_csv(p):
    try:
        with open(p, encoding='utf-8-sig') as f:
            return list(csv.DictReader(f))
    except FileNotFoundError:
        return []

watch = {r['handle']: r for r in read_csv(os.path.join(ROOT, 'anime', 'scout-watchlist.csv'))}
tags = lambda s: [t for t in re.findall(r'#([^\s#]+)', (s or '').lower()) if t not in GENERIC and not t.startswith('fyp')]
aspect = lambda w, h: '?' if not (w and h) else 'vertical' if h / w >= 1.6 else 'square' if 0.9 <= h / w <= 1.1 else 'landscape' if h / w < 0.9 else 'portrait'
k = lambda n: f'{n / 1e6:.1f}M' if n >= 1e6 else f'{n / 1e3:.1f}K' if n >= 1e4 else f'{round(n):,}'
cell = lambda s, n: (s or '').replace('|', '/').replace('\n', ' ').strip()[:n]

# ---- load pulls
posts, accounts = [], {}
for fn in sorted(os.listdir(PULL)):
    if not fn.endswith('.json'):
        continue
    rec = json.load(open(os.path.join(PULL, fn)))
    h = rec['handle']
    items = [i for i in rec['items'] if not i.get('imagePost')]
    for i in items:
        i['t'] = dt.datetime.fromtimestamp(int(i['createTime']), dt.timezone.utc)
        i['age_h'] = (now - i['t']).total_seconds() / 3600
    settled = [i['views'] for i in items if i['age_h'] >= 24]
    med = statistics.median(settled) if settled else None
    st = rec.get('stats') or {}
    tc = defaultdict(int)  # always-on tags (80%+ of the account's posts) say nothing about one post's show
    for i in items:
        for tg in set(tags(i.get('desc'))):
            tc[tg] += 1
    sig = {tg for tg, c in tc.items() if len(items) >= 6 and c / len(items) > 0.8} | {h.lower().strip('._')}
    accounts[h] = {'median': med, 'n': len(items), 'followers': int(st.get('followerCount') or 0), 'nick': rec.get('nickname') or '',
                   'group': (watch.get(h) or {}).get('for', 'other'), 'lane': (watch.get(h) or {}).get('lane', 'not on watchlist'),
                   'newest': max((i['t'] for i in items), default=None), 'sig': ' '.join(sorted('#' + t for t in sig if t != h.lower().strip('._')))}
    for i in items:
        mu_author = i.get('music_author') or ''
        own = (i.get('music_title') or '').startswith('original sound') and mu_author.strip() == accounts[h]['nick'].strip()
        posts.append({**i, 'handle': h, 'x': i['views'] / med if med else None, 'tags': [t for t in tags(i.get('desc')) if t not in sig],
                      'aspect': aspect(i.get('w'), i.get('h')), 'own_sound': own,
                      'sound': f"{i.get('music_title') or '?'} ({mu_author or '?'})"})

if '--csv' in args:
    out = opt('--csv'); os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['handle', 'group', 'video_id', 'posted_utc', 'views', 'x_median', 'likes', 'comments', 'shares', 'saves',
                    'duration_s', 'width', 'height', 'music_title', 'music_author', 'caption'])
        for p in sorted(posts, key=lambda p: (p['handle'], p['t'])):
            w.writerow([p['handle'], accounts[p['handle']]['group'], p['id'], f"{p['t']:%Y-%m-%d %H:%M:%S}", p['views'],
                        f"{p['x']:.2f}" if p['x'] else '', p['likes'], p['comments'], p['shares'], p['saves'], p['duration'],
                        p.get('w'), p.get('h'), p.get('music_title'), p.get('music_author'), p.get('desc')])

# ---- our own recent posts (collision check: a clip goes on one account only)
ours = defaultdict(list)
for h in OURS:
    caps = {r['video_id']: r.get('caption', '') for r in read_csv(os.path.join(ROOT, 'research', 'data', f'{h}_captions.csv'))}
    for r in read_csv(os.path.join(ROOT, 'research', 'data', f'{h}_videos.csv')):
        t = dt.datetime.strptime(r['posted_utc'], '%Y-%m-%d %H:%M:%S').replace(tzinfo=dt.timezone.utc)
        if t >= now - dt.timedelta(days=45):
            for tg in tags(caps.get(r['video_id'])):
                ours[tg].append(f'@{h} {t:%d %b}')

L = [f'# Scout tables (anime_scout.py)', f'Run {now:%Y-%m-%d %H:%M} UTC; window: posts from the last {DAYS} days. '
     'x = views / the account\'s median (posts older than 24 h in this pull). Young = under 72 h old, still climbing. '
     'Tags are caption hashtags minus generic ones and minus each account\'s own always-on tags (listed per account); they mix shows and characters.', '']
groups = ['duskism', 'lostmycheck'] + sorted({a['group'] for a in accounts.values()} - {'duskism', 'lostmycheck'})
sheet = []
for g in groups:
    hs = [h for h, a in accounts.items() if a['group'] == g]
    if not hs:
        continue
    win = [p for p in posts if p['handle'] in hs and p['t'] >= since and p['x'] is not None]
    L += [f'## Group: {g} ({len(hs)} accounts, {len(win)} posts in the window)', '',
          '| Account | Lane (watchlist) | Followers | Posts pulled | Median | Newest post | In window | Tags on 80%+ of its posts |', '|---|---|---|---|---|---|---|---|']
    for h in sorted(hs, key=lambda h: -(accounts[h]['median'] or 0)):
        a = accounts[h]; nw = sum(1 for p in win if p['handle'] == h)
        L.append(f"| @{h} | {cell(a['lane'], 40)} | {a['followers']:,} | {a['n']} | {k(a['median']) if a['median'] else '-'} | "
                 f"{a['newest']:%d %b} | {nw} | {cell(a['sig'], 50) or '-'} |" if a['newest'] else f"| @{h} | {cell(a['lane'], 40)} | {a['followers']:,} | 0 | - | - | 0 | - |")
    # top outliers
    top = sorted([p for p in win if p['views'] >= 2000], key=lambda p: -p['x'])[:15]
    L += ['', f'**Top outliers (x, views >= 2,000), last {DAYS} days**', '',
          '| # | Posted | Account | Views | x | Len | Format | Sound | Caption |', '|---|---|---|---|---|---|---|---|---|']
    for n, p in enumerate(top, 1):
        L.append(f"| {n} | {p['t']:%d %b}{' young' if p['age_h'] < 72 else ''} | @{p['handle']} | {k(p['views'])} | {p['x']:.1f}x | "
                 f"{p['duration']} s | {p['aspect']} {p.get('w')}x{p.get('h')} | {cell('own' if p['own_sound'] else p['sound'], 40)} | {cell(p.get('desc'), 80)} |")
        if n <= 12:
            sheet.append((g, n, p))
    # tags
    by = defaultdict(list)
    for p in win:
        for tg in set(p['tags']):
            by[tg].append(p)
    rows = []
    for tg, ps in by.items():
        xs = [p['x'] for p in ps]
        if len(ps) >= 2 or max(xs) >= 3:
            best = max(ps, key=lambda p: p['x'])
            rows.append((sum(x >= 2 for x in xs), statistics.median(xs), tg, ps, best))
    rows.sort(key=lambda r: (-r[0], -r[1]))
    L += ['', '**Shows / characters (tags on 2+ posts, or one post at 3x+)**', '',
          '| Tag | Posts | Accounts | Median x | Posts >= 2x | Best | On our accounts (45 d) |', '|---|---|---|---|---|---|---|']
    for c2, mx, tg, ps, best in rows[:25]:
        L.append(f"| #{cell(tg, 30)} | {len(ps)} | {len({p['handle'] for p in ps})} | {mx:.2f} | {c2} | "
                 f"@{best['handle']} {best['x']:.1f}x {k(best['views'])} | {', '.join(sorted(set(ours.get(tg, []))))[:60] or '-'} |")
    # sounds
    snd = defaultdict(list)
    for p in win:
        if not p['own_sound']:
            snd[p['sound']].append(p)
    srows = sorted([(len({p['handle'] for p in ps}), max(p['x'] for p in ps), s, ps) for s, ps in snd.items()
                    if len({p['handle'] for p in ps}) >= 2 or max(p['x'] for p in ps) >= 2], key=lambda r: (-r[0], -r[1]))
    L += ['', '**Sounds not made by the poster (on 2+ accounts, or on a 2x+ post)**', '',
          '| Sound (author) | Accounts | Posts | Best x |', '|---|---|---|---|']
    L += [f"| {cell(s, 60)} | {na} | {len(ps)} | {bx:.1f}x |" for na, bx, s, ps in srows[:12]] or ['| none | | | |']
    # length and format
    def bucket_table(keyf, title, order):
        b = defaultdict(list)
        for p in win:
            b[keyf(p)].append(p['x'])
        L.extend(['', f'**{title}**', '', '| Bucket | Posts | Median x | Posts >= 2x |', '|---|---|---|---|'])
        L.extend(f"| {kk} | {len(b[kk])} | {statistics.median(b[kk]):.2f} | {sum(x >= 2 for x in b[kk])} |" for kk in order if b.get(kk))
    lb = lambda p: '<=12 s' if (p['duration'] or 0) <= 12 else '13-17 s' if p['duration'] <= 17 else '18-22 s' if p['duration'] <= 22 else '23 s+'
    bucket_table(lb, 'Length', ['<=12 s', '13-17 s', '18-22 s', '23 s+'])
    bucket_table(lambda p: p['aspect'], 'Format (width x height)', ['vertical', 'portrait', 'square', 'landscape', '?'])
    # small-account breakouts
    br = [p for p in win if accounts[p['handle']]['followers'] < 5000 and p['x'] >= 3 and p['views'] >= 20000]
    L += ['', '**Small accounts (<5K followers) breaking out (3x+, 20K+ views)**', '']
    L += [f"- {p['t']:%d %b} @{p['handle']} ({accounts[p['handle']]['followers']:,} followers): {k(p['views'])}, {p['x']:.1f}x, "
          f"{p['duration']} s, {cell(p.get('desc'), 80)}" for p in sorted(br, key=lambda p: -p['x'])] or ['- none']
    L.append('')

# ---- cover sheet (other accounts' grid covers only)
if '--sheet' in args and sheet:
    from PIL import Image, ImageDraw
    W, H, cols = 180, 320, 6
    rows_n = sum((sum(1 for s in sheet if s[0] == g) + cols - 1) // cols for g in groups)
    img = Image.new('RGB', (cols * W, rows_n * (H + 34) + 10), 'white'); d = ImageDraw.Draw(img)
    y, blocked = 0, None
    for g in groups:
        gs = [s for s in sheet if s[0] == g]
        for i, (_, n, p) in enumerate(gs):
            x0, y0 = (i % cols) * W, y + (i // cols) * (H + 34)
            tile = None
            if not blocked and p.get('cover'):
                try:
                    b = urllib.request.urlopen(urllib.request.Request(p['cover'], headers={'User-Agent': UA, 'Referer': 'https://www.tiktok.com/'}), timeout=30).read()
                    tile = Image.open(io.BytesIO(b)).convert('RGB')
                except urllib.error.HTTPError as e:
                    if e.code in (403, 429):
                        blocked = f'cover fetch stopped at HTTP {e.code} (rule 4)'
                except Exception:
                    pass
            if tile:
                tile.thumbnail((W - 4, H)); img.paste(tile, (x0 + 2, y0 + 2))
            else:
                d.rectangle([x0 + 2, y0 + 2, x0 + W - 2, y0 + H], fill='#ccc'); d.text((x0 + 10, y0 + 150), 'no cover', fill='black')
            d.text((x0 + 4, y0 + H + 4), f"{g[:4]} #{n} @{p['handle'][:16]}", fill='black')
            d.text((x0 + 4, y0 + H + 18), f"{p['x']:.1f}x {k(p['views'])} {p['duration']}s {p['aspect'][:4]}", fill='black')
        y += ((len(gs) + cols - 1) // cols) * (H + 34)
    os.makedirs(os.path.dirname(opt('--sheet')) or '.', exist_ok=True)
    img.save(opt('--sheet'), quality=82)
    L.append(f"Cover sheet: `{opt('--sheet')}` (top 12 outliers per group, numbered as in the tables)" + (f'; {blocked}' if blocked else ''))
print('\n'.join(L))
