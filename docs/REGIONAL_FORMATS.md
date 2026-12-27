# Regional Formats (Phase 24, §10)

Region is **independent of language**: Filipino with
region US formats dates as US; English with region PH
shows ₱. The Center's Region tab previews live formats
for the chosen combination; `dayo-lang formats <tag>`
prints the same for any tag.

## Implemented (CLDR-subset, `dayo_i18n.locales`)

22 locales over the 17 registry languages, including:

- Date patterns + month/weekday names (en/es/de/fr/pt/
  nl/id/vi/ar/hi/ru/he/ja/ko/zh/th), Thai **Buddhist year**
  (2026 → 2569), Chinese/Japanese/Korean patterns.
- 12-hour vs 24-hour clocks per locale, plus a per-user
  `clock24` preference (`dayo-lang intent "24-hour clock"`).
- Number grouping: western (1,234,567.89 / de 1.234.567,89)
  and **Indian lakh/crore** (hi_IN 12,34,567.89);
  Arabic-Indic digits for ar_EG/ar_SA (١٬٢٣٤٫٥).
- Currency symbols/patterns: `$1,234.50`, `1.234,50 €`,
  `₱1,234.50`, `¥`/`₹`/`₽`/`฿`/`₪`… (0-digit JPY/KRW/IDR/VND).
- Week start (Sunday en_US, Monday de_DE…) and
  measurement (imperial en_US, metric elsewhere).

Verified live examples (2026-12-27): en_US `12/27/2026`,
de_DE `27.12.2026`, ja_JP `2026/12/27`, th_TH `27/12/2569`,
es_ES `1.234,50 €`.

## Limits

This is a deliberate CLDR *subset*: locales outside the
table resolve to the language's home-region entry or
en_US data. For full ICU/CLDR coverage in third-party
apps, Qt `QLocale`/glibc remain authoritative — Dayo's
formatter exists so Dayo surfaces are consistent and
headlessly testable. Day-vs-month ambiguity warnings are
the preview's job: check `dayo-lang formats <tag>` before
switching regions.
