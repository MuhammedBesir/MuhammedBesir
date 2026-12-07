#!/usr/bin/env python3
"""GitHub profil kartını (dark_mode.svg, light_mode.svg) üretir.

Soldaki ASCII çizim ascii.txt dosyasından okunur. Sağdaki bilgiler aşağıdaki
PROFILE listesinden, istatistikler GitHub API'sinden gelir. Yaş (Uptime) her
çalıştırmada yeniden hesaplanır.

Kullanım: GITHUB_TOKEN=... python3 generate.py
"""

import datetime as dt
import json
import os
import time
import urllib.request
from xml.sax.saxutils import escape

LOGIN = "MuhammedBesir"
BIRTHDAY = dt.date(2003, 6, 16)
HEADER = "muhammed@besir"
WIDTH = 66  # sağ sütunun karakter genişliği

# (anahtar, değer) satırları; None boş satır, ("§", başlık) bölüm başlığı
PROFILE = [
    ("OS", "Fedora Linux (KDE), Windows 11, Android"),
    ("Uptime", "{uptime}"),
    ("Host", "Eskişehir Technical University"),
    ("Kernel", "Computer Engineering Student"),
    ("IDE", "T3 Code"),
    None,
    ("Languages.Programming", "TypeScript, JavaScript, Python, Kotlin"),
    ("Languages.Computer", "HTML, CSS, SQL, JSON"),
    ("Languages.Real", "Turkish, English, Arabic, French"),
    None,
    ("Hobbies.Finance", "BIST & crypto TA, algo finance, blockchain"),
    ("Hobbies.Growth", "Psychology, motivation, reading"),
    ("Hobbies.Social", "Chess, football, music, cultures"),
    None,
    ("§", "Contact"),
    ("LinkedIn", "muhammed-beşir"),
    ("GitHub", LOGIN),
    None,
    ("§", "GitHub Stats"),
    ("STATS", None),
]

THEMES = {
    "dark_mode.svg": {
        "art": "ascii.txt", "bg": "#161b22", "text": "#c9d1d9", "key": "#ffa657", "value": "#a5d6ff",
        "dim": "#616e7f", "add": "#3fb950", "del": "#f85149",
    },
    "light_mode.svg": {
        "art": "ascii-light.txt", "bg": "#f6f8fa", "text": "#24292f", "key": "#953800", "value": "#0a3069",
        "dim": "#c2cfde", "add": "#1a7f37", "del": "#cf222e",
    },
}

NBSP = "\u00a0"  # SVG baştaki/ardışık boşlukları yutmasın diye

TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")


# ---------------------------------------------------------------- GitHub API
def _request(url, data=None):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-card"}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.status, json.loads(resp.read() or b"null")


def graphql(query, **variables):
    body = json.dumps({"query": query, "variables": variables}).encode()
    _, payload = _request("https://api.github.com/graphql", body)
    if payload.get("errors"):
        raise RuntimeError(payload["errors"])
    return payload["data"]


def fetch_stats():
    data = graphql(
        """
        query($login: String!) {
          user(login: $login) {
            createdAt
            followers { totalCount }
            repositories(first: 100, ownerAffiliations: OWNER) {
              totalCount
              nodes { name isFork stargazerCount }
            }
            repositoriesContributedTo(
              includeUserRepositories: true
              contributionTypes: [COMMIT, PULL_REQUEST, REPOSITORY]
            ) { totalCount }
          }
        }
        """,
        login=LOGIN,
    )["user"]
    repos = data["repositories"]["nodes"]

    # Commit sayısı: hesabın açıldığı yıldan bugüne yıl yıl
    start_year = int(data["createdAt"][:4])
    commits = 0
    for year in range(start_year, dt.date.today().year + 1):
        c = graphql(
            """
            query($login: String!, $from: DateTime!, $to: DateTime!) {
              user(login: $login) {
                contributionsCollection(from: $from, to: $to) {
                  totalCommitContributions
                  restrictedContributionsCount
                }
              }
            }
            """,
            login=LOGIN, **{"from": f"{year}-01-01T00:00:00Z", "to": f"{year}-12-31T23:59:59Z"},
        )["user"]["contributionsCollection"]
        commits += c["totalCommitContributions"]

    # Kod satırı: kendi (fork olmayan) repolarındaki eklenen/silinen satırlar
    added = deleted = 0
    for repo in repos:
        if repo["isFork"]:
            continue
        url = f"https://api.github.com/repos/{LOGIN}/{repo['name']}/stats/contributors"
        for _ in range(6):  # GitHub istatistikleri ilk istekte 202 ile hazırlar
            status, stats = _request(url)
            if status == 200:
                break
            time.sleep(5)
        for contributor in stats or []:
            if (contributor.get("author") or {}).get("login", "").lower() == LOGIN.lower():
                for week in contributor["weeks"]:
                    added += week["a"]
                    deleted += week["d"]

    return {
        "repos": data["repositories"]["totalCount"],
        "contributed": data["repositoriesContributedTo"]["totalCount"],
        "stars": sum(r["stargazerCount"] for r in repos),
        "commits": commits,
        "followers": data["followers"]["totalCount"],
        "added": added,
        "deleted": deleted,
    }


# ---------------------------------------------------------------- Metin
def uptime(today=None):
    today = today or dt.date.today()
    years = today.year - BIRTHDAY.year
    months = today.month - BIRTHDAY.month
    days = today.day - BIRTHDAY.day
    if days < 0:
        months -= 1
        prev_month_end = today.replace(day=1) - dt.timedelta(days=1)
        days += prev_month_end.day
    if months < 0:
        years -= 1
        months += 12
    plural = lambda n, w: f"{n} {w}{'' if n == 1 else 's'}"
    return f"{plural(years, 'year')}, {plural(months, 'month')}, {plural(days, 'day')}"


def kv(key, value, width):
    """'. Key: ....... value' satırını parçalar halinde döndürür."""
    prefix = f". {key}:"
    dots = width - len(prefix) - len(value) - 2
    return [("dim", ". "), ("key", key), ("text", ":"), ("dim", " " + "." * max(1, dots) + " "), ("value", value)]


def pair(k1, v1, w1, k2, v2):
    left = kv(k1, v1, w1)
    right = kv(k2, v2, WIDTH - w1 - 3 + 2)  # ". " öneki sağ yarıda yok
    right[0] = ("dim", "")
    return left + [("text", " | ")] + right


def heading(title):
    text = f"- {title} "
    return [("text", "- "), ("text", title + " "), ("dim", "─" * (WIDTH - len(text)))]


def build_lines(stats):
    fmt = lambda n: f"{n:,}"
    lines = [[("text", HEADER + " "), ("dim", "─" * (WIDTH - len(HEADER) - 1))]]
    for row in PROFILE:
        if row is None:
            lines.append([("dim", ".")])
        elif row[0] == "§":
            lines.append(heading(row[1]))
        elif row[0] == "STATS":
            lines.append(pair("Repos", f"{stats['repos']} {{Contributed: {stats['contributed']}}}", 36,
                              "Stars", fmt(stats["stars"])))
            lines.append(pair("Commits", fmt(stats["commits"]), 36, "Followers", fmt(stats["followers"])))
            loc = stats["added"] - stats["deleted"]
            diff = f"( {fmt(stats['added'])}++, {fmt(stats['deleted'])}-- )"
            parts = kv("Lines of Code on GitHub", f"{fmt(loc)} {diff}", WIDTH)
            parts[-1] = ("value", fmt(loc) + " ")
            parts += [("text", "( "), ("add", f"{fmt(stats['added'])}++"), ("text", ", "),
                      ("del", f"{fmt(stats['deleted'])}--"), ("text", " )")]
            lines.append(parts)
        else:
            key, value = row
            lines.append(kv(key, value.format(uptime=uptime()), WIDTH))
    return lines


# ---------------------------------------------------------------- SVG
def render(lines, art, theme):
    font, line_h, char_w = 16, 20, 9.6
    # Portre daha küçük yazıyla çizilir: aynı alana 50x31 karakter sığar, yüz daha net çıkar
    art_font, art_line_h, art_char_w = 13, 16, 7.8
    art_x, top = 15, 30
    info_x = art_x + 51 * art_char_w
    width = int(info_x + (WIDTH + 1) * char_w)
    height = int(max(top + len(lines) * line_h, top + len(art) * art_line_h))

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" font-family="ConsolasFallback,Consolas,\'DejaVu Sans Mono\',monospace" '
        f'width="{width}px" height="{height}px" font-size="{font}px">',
        "<style>"
        f".text{{fill:{theme['text']}}} .key{{fill:{theme['key']}}} .value{{fill:{theme['value']}}} "
        f".dim{{fill:{theme['dim']}}} .add{{fill:{theme['add']}}} .del{{fill:{theme['del']}}} "
        "text,tspan{white-space:pre}"
        "</style>",
        f'<rect width="{width}px" height="{height}px" fill="{theme["bg"]}" rx="15"/>',
        f'<text x="{art_x}" y="{top}" class="text" font-size="{art_font}px">',
    ]
    for i, line in enumerate(art):
        out.append(f'<tspan x="{art_x}" y="{top + i * art_line_h}">{escape(line.replace(" ", NBSP))}</tspan>')
    out.append("</text>")
    out.append(f'<text x="{info_x}" y="{top}" class="text">')
    for i, parts in enumerate(lines):
        spans = "".join(f'<tspan class="{cls}">{escape(txt.replace(" ", NBSP))}</tspan>' for cls, txt in parts if txt)
        out.append(f'<tspan x="{info_x}" y="{top + i * line_h}">{spans}</tspan>')
    out.append("</text></svg>")
    return "\n".join(out) + "\n"


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    lines = build_lines(fetch_stats())
    for name, theme in THEMES.items():
        # Koyu temada parlak alanlar, açık temada koyu alanlar yoğun karakterle çizilir
        with open(os.path.join(here, theme["art"]), encoding="utf-8") as f:
            art = f.read().rstrip("\n").split("\n")
        with open(os.path.join(here, name), "w", encoding="utf-8") as f:
            f.write(render(lines, art, theme))
    print("Kart güncellendi:", ", ".join(THEMES))


if __name__ == "__main__":
    main()
