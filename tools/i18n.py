#!/usr/bin/env python3
"""kakesu-lp の共通部分（head の alternate・ヘッダー・フッター）を全言語ぶん書き戻す。

各 HTML は次の3つの目印を持つ。目印のあいだはこのスクリプトが上書きするので、
手で書かない。目印の外（title / description / 本文）だけを手で書く。

    <!--chrome:alt-->   ... <!--/chrome:alt-->
    <!--chrome:head-->  ... <!--/chrome:head-->
    <!--chrome:foot-->  ... <!--/chrome:foot-->

使い方: python3 tools/i18n.py        （全ファイルを書き戻す）
        python3 tools/i18n.py --check（差分が出るなら異常終了。CI 用）
"""
from __future__ import annotations

import hashlib
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = "https://fukuidinotech.github.io/kakesu-lp/"

# en は repo 直下、ほかは同名のサブディレクトリ（2026-10-25 に直下を ja から en に替えた）。
# 旧 en/ は出荷済みアプリとストアが開くので転送ページとして残している（このスクリプトは触らない）
PAGES = ["index.html", "features.html", "guide.html",
         "terms.html", "privacy.html", "contact.html"]

LANGS = {
    "en": {
        "dir": "", "native": "English",
        "nav": ["Home", "Features", "Guide", "Contact"],
        "foot": ["Home", "Features", "Guide", "Terms", "Privacy", "Contact"],
        "pick": "Choose a language",
    },
    "ja": {
        "dir": "ja", "native": "日本語",
        "nav": ["ホーム", "機能", "使い方", "お問い合わせ"],
        "foot": ["ホーム", "機能一覧", "使い方", "利用規約", "プライバシーポリシー", "お問い合わせ"],
        "pick": "言語を選ぶ",
    },
    "de": {
        "dir": "de", "native": "Deutsch",
        "nav": ["Start", "Funktionen", "Anleitung", "Kontakt"],
        "foot": ["Start", "Funktionen", "Anleitung", "Nutzungsbedingungen", "Datenschutz", "Kontakt"],
        "pick": "Sprache wählen",
    },
    "fr": {
        "dir": "fr", "native": "Français",
        "nav": ["Accueil", "Fonctionnalités", "Guide", "Contact"],
        "foot": ["Accueil", "Fonctionnalités", "Guide", "Conditions", "Confidentialité", "Contact"],
        "pick": "Choisir la langue",
    },
    "es": {
        "dir": "es", "native": "Español",
        "nav": ["Inicio", "Funciones", "Guía", "Contacto"],
        "foot": ["Inicio", "Funciones", "Guía", "Términos", "Privacidad", "Contacto"],
        "pick": "Elegir idioma",
    },
    "ko": {
        "dir": "ko", "native": "한국어",
        "nav": ["홈", "기능", "사용법", "문의"],
        "foot": ["홈", "기능 목록", "사용법", "이용약관", "개인정보 처리방침", "문의"],
        "pick": "언어 선택",
    },
    "zh-Hans": {
        "dir": "zh-Hans", "native": "简体中文",
        "nav": ["首页", "功能", "使用方法", "联系"],
        "foot": ["首页", "功能一览", "使用方法", "使用条款", "隐私政策", "联系"],
        "pick": "选择语言",
    },
    "zh-Hant": {
        "dir": "zh-Hant", "native": "繁體中文",
        "nav": ["首頁", "功能", "使用方式", "聯絡"],
        "foot": ["首頁", "功能一覽", "使用方式", "使用條款", "隱私權政策", "聯絡"],
        "pick": "選擇語言",
    },
}

FOOT_PAGES = ["index.html", "features.html", "guide.html",
              "terms.html", "privacy.html", "contact.html"]
NAV_PAGES = ["index.html", "features.html", "guide.html", "contact.html"]


def url_for(lang: str, page: str) -> str:
    d = LANGS[lang]["dir"]
    return BASE + (f"{d}/{page}" if d else page)


def rel(from_lang: str, to_lang: str, page: str) -> str:
    """from_lang のページから to_lang の同じページへの相対パス"""
    src, dst = LANGS[from_lang]["dir"], LANGS[to_lang]["dir"]
    if src == dst:
        return page
    up = "../" if src else ""
    return f"{up}{dst}/{page}" if dst else f"{up}{page}"


def asset(lang: str, name: str) -> str:
    """style.css や shots/ は repo 直下に1つだけ置く"""
    return f"../{name}" if LANGS[lang]["dir"] else name


_css_version: str | None = None


def css_version() -> str:
    """`style.css` の中身から作る短い印。**手で上げない。**

    HTML と CSS は別々にキャッシュされる。GitHub Pages は両方に `max-age=600` を付けるので、
    CSS を変えた直後は「新しい HTML ＋ 古い CSS」で見る人が出る。
    markup はあるのにそれを整える規則が無い、という壊れ方をして、
    言語切替が素の箇条書きになって縦に伸びた（2026-09-11 に実際に起きた）。

    URL に中身の印を入れておけば、CSS を直した時点で URL も変わるので必ず取り直しになる。
    **中身から導出しているので上げ忘れが起きない。**
    CSS を直して書き戻しを忘れたら `--check` が落ちる（`/lp-sync` の L9）
    """
    global _css_version
    if _css_version is None:
        data = (ROOT / "style.css").read_bytes()
        _css_version = hashlib.sha256(data).hexdigest()[:8]
    return _css_version


def share_tags(lang: str, page: str) -> list[str]:
    """SNS で共有されたときの題名・説明・画像。

    題名と説明は**そのページの `<title>` と description から作る**（二重に書かない）。
    ページに手書きの og: があれば、それを残して足さない。画像は ja と、それ以外（英語）の2枚。
    元と撮り直し方は ~/work/apps/tools/ogp/（この repo の外）
    """
    text = (ROOT / LANGS[lang]["dir"] / page).read_text(encoding="utf-8")
    head = re.sub(r"<!--chrome:alt-->.*?<!--/chrome:alt-->", "", text.split("</head>")[0], flags=re.S)
    title = re.search(r"<title>(.*?)</title>", head, re.S)
    about = re.search(r'<meta name="description" content="([^"]*)"', head)
    image = f'{BASE}og-{"ja" if lang == "ja" else "en"}.png'
    tags = [("property", "og:type", "website"), ("property", "og:url", url_for(lang, page))]
    if title:
        tags.append(("property", "og:title", title.group(1).strip().replace('"', "&quot;")))
    if about:
        tags.append(("property", "og:description", about.group(1)))
    tags += [("property", "og:image", image), ("property", "og:image:width", "1200"),
             ("property", "og:image:height", "630"), ("name", "twitter:card", "summary_large_image")]
    return [f'<meta {kind}="{name}" content="{value}">' for kind, name, value in tags
            if f'{kind}="{name}"' not in head]


def block_alt(lang: str, page: str) -> str:
    lines = [f'<link rel="canonical" href="{url_for(lang, page)}">']
    for other in LANGS:
        lines.append(f'<link rel="alternate" hreflang="{other}" href="{url_for(other, page)}">')
    # 一致する言語が無い人には英語を出す
    lines.append(f'<link rel="alternate" hreflang="x-default" href="{url_for("en", page)}">')
    lines.append(f'<link rel="icon" href="{asset(lang, "icon-512.png")}">')
    lines.append(f'<link rel="apple-touch-icon" href="{asset(lang, "icon-512.png")}">')
    lines.append(
        f'<link rel="stylesheet" href="{asset(lang, "style.css")}?v={css_version()}">')
    lines += share_tags(lang, page)
    return "\n".join(lines)


# **言語の自動振り分けは入れない（2026-09-11 に一度入れて外した）。**
#
# ルート URL を直に踏んだ人に日本語が出るのを JS で振り分けようとしたが、やめた。
#
# - 効くのは「共有リンク・直打ち」だけ。App Store（`fastlane/metadata/*/marketing_url.txt`）と
#   アプリ内（`SiteLinks.swift`）はどちらも言語別 URL を指しているので通らない。
#   その1本にも右上の言語切替がある以上、省けるのは「自分で1回選ぶ手間」だけだった
# - 代わりに、サイト唯一の「外から書ける値（?lang= / localStorage）を遷移先に変える」
#   コードを抱えることになる。実際に2度続けて穴を開けた
#   （検証なしで外部 URL へ飛ばせた／表をオブジェクトにして constructor が素通りした）
# - 分析 SDK を入れない方針なので、ルートにどれだけ人が来ているか測れない。
#   効果を確かめられない機能のためにリスクだけが常駐する
#
# 入口の振り分けは `hreflang`（`block_alt`）と言語切替（`block_head`）に任せる。
# もし公開後に「共有リンクから来る人が多い」と分かったら作り直す。
# **そのときは急ぎではないので、入れる前に人のレビューを通すこと。**


def block_head(lang: str, page: str) -> str:
    cfg = LANGS[lang]
    out = ['<header class="site-header">', '  <div class="inner">',
           f'    <a class="brand" href="{rel(lang, lang, "index.html")}">',
           f'      <img src="{asset(lang, "icon-512.png")}" width="28" height="28" alt="">',
           '      Kakesu', '    </a>', '    <nav>']
    for name, label in zip(NAV_PAGES, cfg["nav"]):
        cur = ' aria-current="page"' if name == page else ""
        out.append(f'      <a href="{name}"{cur}>{label}</a>')
    out.append('    </nav>')
    # 言語切替。JS を使わない（GitHub Pages に置くだけで動くようにする）
    out.append('    <details class="langpick">')
    out.append(f'      <summary aria-label="{cfg["pick"]}">{cfg["native"]}</summary>')
    out.append('      <ul>')
    for other, ocfg in LANGS.items():
        cur = ' aria-current="true"' if other == lang else ""
        out.append(f'        <li><a lang="{other}" hreflang="{other}" '
                   f'href="{rel(lang, other, page)}"{cur}>{ocfg["native"]}</a></li>')
    out.append('      </ul>')
    out.append('    </details>')
    out.append('  </div>')
    out.append('</header>')
    return "\n".join(out)


def block_foot(lang: str, page: str) -> str:
    cfg = LANGS[lang]
    out = ['<footer class="site-footer">', '  <div class="inner">', '    <nav>']
    for name, label in zip(FOOT_PAGES, cfg["foot"]):
        out.append(f'      <a href="{name}">{label}</a>')
    out.append('    </nav>')
    out.append('    <p class="copy">© 2026 Toru Fukui</p>')
    out.append('  </div>')
    out.append('</footer>')
    return "\n".join(out)


BLOCKS = {"alt": block_alt, "head": block_head, "foot": block_foot}


def apply(text: str, lang: str, page: str) -> str:
    for key, fn in BLOCKS.items():
        pattern = re.compile(f"(<!--chrome:{key}-->).*?(<!--/chrome:{key}-->)", re.S)
        if not pattern.search(text):
            raise SystemExit(f"目印 chrome:{key} が無い: {lang}/{page}")
        text = pattern.sub(lambda m: f"{m.group(1)}\n{fn(lang, page)}\n{m.group(2)}", text)
    # <html lang> も合わせる
    text = re.sub(r'<html lang="[^"]*">', f'<html lang="{lang}">', text, count=1)
    return text


def sitemap() -> str:
    """Search Console に渡す一覧。URL は各ページの canonical と同じにする（転送ページは入れない）"""
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for lang in LANGS:
        for page in PAGES:
            out.append(f"  <url><loc>{url_for(lang, page)}</loc></url>")
    out.append("</urlset>")
    return "\n".join(out) + "\n"


def main() -> int:
    check = "--check" in sys.argv
    stale, missing = [], []
    for lang, cfg in LANGS.items():
        for page in PAGES:
            path = ROOT / cfg["dir"] / page if cfg["dir"] else ROOT / page
            if not path.exists():
                missing.append(str(path.relative_to(ROOT)))
                continue
            before = path.read_text(encoding="utf-8")
            after = apply(before, lang, page)
            if before != after:
                stale.append(str(path.relative_to(ROOT)))
                if not check:
                    path.write_text(after, encoding="utf-8")

    sm, want = ROOT / "sitemap.xml", sitemap()
    if not sm.exists() or sm.read_text(encoding="utf-8") != want:
        stale.append(sm.name)
        if not check:
            sm.write_text(want, encoding="utf-8")

    for name in missing:
        print(f"無い: {name}")
    for name in stale:
        print(("ずれ: " if check else "直した: ") + name)
    if check and (stale or missing):
        return 1
    if missing:
        return 1
    if not stale:
        print("共通部分は全ページ一致")
    return 0


if __name__ == "__main__":
    sys.exit(main())
