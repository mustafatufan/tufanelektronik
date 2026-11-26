#!/usr/bin/env python3
"""Builds the site: one static page per language.

    python3 _src/build.py

Reads   _src/template.html      the page, with {{key}} placeholders
        _src/i18n/<lang>.json   the texts for one language
Writes  index.html              Turkish, the main language
        <lang>/index.html       every other language
        sitemap.xml

Placeholders: {{key}} is HTML-escaped, {{key|raw}} is inserted as is,
{{key|json}} is escaped for use inside a JSON string.
Whole lines can be switched per page: put {{#if key}} and {{/if}} (or {{#unless key}}
and {{/unless}}) on lines of their own around them.
Folders starting with "_" are not published by GitHub Pages.
"""
import datetime
import json
import re
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent
ROOT = SRC.parent
SITE = "https://tufanelektronik.com/"
MAIN = "tr"
FOUNDED = 1984

# Language -> country whose flag (flags/<country>.png) is shown next to it in the menu.
# Menu order: Turkish, English, German, then by number of native speakers worldwide, largest first
# (millions, from Wikipedia's language infoboxes, November 2026).
FLAGS = {
    "tr": "tr", "en": "gb", "de": "de",
    "es": "es",  # 519
    "pt": "pt",  # 250
    "fr": "fr",  # 74
    "it": "it",  # 65
    "pl": "pl",  # 40
    "nl": "nl",  # 25
    "ro": "ro",  # 22
    "el": "gr",  # 13.5
    "hu": "hu",  # 12.1
    "sv": "se",  # 9.9
    "cs": "cz",  # 9.8
    "bg": "bg",  # 6.8
    "da": "dk",  # 5.5
    "sk": "sk",  # 5.4
    "hr": "hr",  # 5.1
    "fi": "fi",  # 5.0
    "lt": "lt",  # 4.0
    "sl": "si",  # 2.5
    "lv": "lv",  # 1.5
    "et": "ee",  # 1.2
    "mt": "mt",  # 0.57
    "ga": "ie",  # no first-language figure; about 72,000 daily speakers
}
LANGS = list(FLAGS)
FLAG_WIDTH = 20  # CSS pixels; the files are 80px wide so they stay sharp on dense screens

T = "\t"


def flag_img(lang, root, lazy):
    """<img> for a language's flag, with the height taken from the file so the page does not jump."""
    path = ROOT / "flags" / (FLAGS[lang] + ".png")
    if not path.exists():
        sys.exit("%s: flag image %s is missing" % (lang, path.relative_to(ROOT)))
    header = path.read_bytes()[:24]
    width, height = int.from_bytes(header[16:20], "big"), int.from_bytes(header[20:24], "big")
    return '<img class="flag" src="%sflags/%s.png" alt="" width="%d" height="%d"%s>' % (
        root, FLAGS[lang], FLAG_WIDTH, round(FLAG_WIDTH * height / width), ' loading="lazy"' if lazy else "")


def esc(text):
    """Escape for HTML text and double-quoted attributes."""
    return (str(text).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def plural_category(lang, n):
    """CLDR plural category of a whole number (same answer as Intl.PluralRules in the browser)."""
    n10, n100 = n % 10, n % 100
    if lang == "pl":
        if n == 1:
            return "one"
        return "few" if 2 <= n10 <= 4 and not 12 <= n100 <= 14 else "many"
    if lang == "hr":
        if n10 == 1 and n100 != 11:
            return "one"
        return "few" if 2 <= n10 <= 4 and not 12 <= n100 <= 14 else "other"
    if lang in ("cs", "sk"):
        if n == 1:
            return "one"
        return "few" if 2 <= n <= 4 else "other"
    if lang == "sl":
        return {1: "one", 2: "two", 3: "few", 4: "few"}.get(n100, "other")
    if lang == "lt":
        if 11 <= n100 <= 19 or n10 == 0:
            return "other"
        return "one" if n10 == 1 else "few"
    if lang == "lv":
        if n10 == 0 or 11 <= n100 <= 19:
            return "zero"
        return "one" if n10 == 1 else "other"
    if lang == "ro":
        if n == 1:
            return "one"
        return "few" if n == 0 or 1 <= n100 <= 19 else "other"
    if lang == "ga":
        if n in (1, 2):
            return "one" if n == 1 else "two"
        if 3 <= n <= 10:
            return "few" if n <= 6 else "many"
        return "other"
    if lang == "mt":
        if n in (1, 2):
            return "one" if n == 1 else "two"
        if n == 0 or 3 <= n100 <= 10:
            return "few"
        return "many" if 11 <= n100 <= 19 else "other"
    return "one" if n == 1 else "other"


def url_of(lang):
    return SITE if lang == MAIN else SITE + lang + "/"


def href_between(current, target):
    """Relative link from one language's page to another's (works on any host or sub-path)."""
    if target == MAIN:
        return "./" if current == MAIN else "../"
    return target + "/" if current == MAIN else "../" + target + "/"


def footer_html(lang, strings, years):
    html = strings["footer"].replace("{n}", '<span id="years">%d</span>' % years)
    forms = strings.get("years_forms")
    if "{unit}" in html:
        if not forms or "other" not in forms:
            sys.exit('%s: footer uses {unit}, so "years_forms" needs at least an "other" form' % lang)
        word = forms.get(plural_category(lang, years), forms["other"])
        data = esc(json.dumps(forms, ensure_ascii=False, separators=(",", ":")))
        html = html.replace("{unit}", '<span id="years-unit" data-forms="%s">%s</span>' % (data, esc(word)))
    return html


def render(template, context, lang):
    empty = "\x00"  # marks a placeholder with nothing to show, so its whole line can be dropped

    def substitute(match):
        key, mode = match.group(1), match.group(2)
        if key not in context:
            sys.exit('%s: template uses {{%s}} but it is not defined' % (lang, key))
        value = context[key]
        if value == "":
            return empty
        if mode == "raw":
            return value
        if mode == "json":
            return json.dumps(value, ensure_ascii=False)[1:-1].replace("</", "<\\/")
        return esc(value)

    def conditional(match):
        kind, key, body = match.group(1), match.group(2), match.group(3)
        if key not in context:
            sys.exit('%s: template uses {{#%s %s}} but it is not defined' % (lang, kind, key))
        return body if bool(context[key]) == (kind == "if") else ""

    template = re.sub(r"(?ms)^[ \t]*\{\{#(if|unless) (\w+)\}\}[ \t]*\n(.*?)^[ \t]*\{\{/\1\}\}[ \t]*\n", conditional, template)
    page = re.sub(r"\{\{\s*(\w+)(?:\|(\w+))?\s*\}\}", substitute, template)
    page = re.sub(r"(?m)^[ \t]*\x00[ \t]*\n", "", page).replace(empty, "")
    if "{{" in page:
        sys.exit("%s: unresolved template tag near: %s" % (lang, page[page.index("{{"):][:60]))
    return page


def main():
    template = (SRC / "template.html").read_text(encoding="utf-8")
    i18n = {lang: json.loads((SRC / "i18n" / (lang + ".json")).read_text(encoding="utf-8")) for lang in LANGS}

    # every language must define exactly the same texts as the main one, apart from the optional ones:
    # years_forms (only where "years" changes with the number), address_note (the landmark hint under
    # the street address, currently Turkish only), country (last address line, left out in Turkish)
    # and contact_languages ("We can speak Turkish or German", left out in Turkish)
    optional = {"years_forms", "address_note", "country", "contact_languages"}
    expected = set(i18n[MAIN]) - optional
    for lang, strings in i18n.items():
        keys = set(strings) - optional
        if keys != expected:
            sys.exit("%s.json: missing %s, unexpected %s" % (lang, sorted(expected - keys), sorted(keys - expected)))
        empty = [k for k in keys if not str(strings[k]).strip()]
        if empty:
            sys.exit("%s.json: empty texts %s" % (lang, empty))

    years = datetime.date.today().year - FOUNDED
    hreflang = "\n".join('%s<link rel="alternate" hreflang="%s" href="%s">' % (T, lang, url_of(lang)) for lang in LANGS)
    hreflang += '\n%s<link rel="alternate" hreflang="x-default" href="%s">' % (T, SITE)

    for lang in LANGS:
        strings = i18n[lang]
        root = "" if lang == MAIN else "../"
        menu = "\n".join(
            '%s<li><a href="%s" lang="%s" hreflang="%s"%s>%s%s</a></li>' % (
                T * 5, href_between(lang, other), other, other,
                ' aria-current="page"' if other == lang else "",
                flag_img(other, root, lazy=True), esc(i18n[other]["name"]))
            for other in LANGS)
        context = dict(strings)
        context.update(
            lang=lang,
            lang_code_upper=lang.upper(),
            url=url_of(lang),
            root=root,
            current_flag=flag_img(lang, root, lazy=False),
            address_note_line="<em>%s</em><br>" % esc(strings["address_note"]) if strings.get("address_note") else "",
            # the two landline numbers are listed on the main (Turkish) page only;
            # every other page offers the WhatsApp number and Facebook
            landlines=lang == MAIN,
            contact_languages_suffix=" " + strings["contact_languages"] if strings.get("contact_languages") else "",
            country=strings.get("country", ""),
            country_break="<br>" if strings.get("country") else "",
            hreflang_links=hreflang,
            lang_menu_items=menu,
            footer_html=footer_html(lang, strings, years),
        )
        page = render(template, context, lang)
        target = ROOT / "index.html" if lang == MAIN else ROOT / lang / "index.html"
        target.parent.mkdir(exist_ok=True)
        target.write_text(page, encoding="utf-8")

    today = datetime.date.today().isoformat()
    urls = "\n".join(
        "  <url>\n    <loc>%s</loc>\n    <lastmod>%s</lastmod>\n  </url>" % (url_of(lang), today) for lang in LANGS)
    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n%s\n</urlset>\n' % urls, encoding="utf-8")

    print("built %d pages (%d years in business)" % (len(LANGS), years))


if __name__ == "__main__":
    main()
