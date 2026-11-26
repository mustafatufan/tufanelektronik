# [Tufan Elektronik](https://tufanelektronik.com)

One static page per language, served by GitHub Pages. Turkish is the main language at `/`; the 24 official EU languages live at `/en/`, `/de/`, `/fr/` and so on.

## Editing

`index.html`, `<lang>/index.html` and `sitemap.xml` are generated, so do not edit them by hand.

- Layout, styles, phone numbers, address, opening hours: `_src/template.html`. The two landline numbers sit inside `{{#if landlines}}` blocks, so they appear on the Turkish page only; the other pages show the WhatsApp number.
- Texts of one language: `_src/i18n/<lang>.json` (Turkish is `tr.json`)

Then rebuild and commit the result:

```sh
python3 _src/build.py
```

The build stops with a message if a language file is missing a text that `tr.json` has. Four entries are optional: `years_forms`, `address_note` (the landmark hint under the street address, which only the Turkish page shows), and `country` (the last address line) and `contact_languages` ("We can speak Turkish or German"), which every page except the Turkish one shows.

## Adding a language

1. Copy `_src/i18n/en.json` to `_src/i18n/<code>.json` and translate it.
2. Add the language and its flag's country code to `FLAGS` in `_src/build.py`, and put the flag image (80px wide PNG) in `flags/<country>.png`. The existing flags are public-domain images from flagcdn.com.
3. If "years" changes form with the number in that language, use `{n} {unit}` in `footer`, list the forms in `years_forms` (see `pl.json`) and add the language's rule to `plural_category` in `_src/build.py`.
4. Run the build.
