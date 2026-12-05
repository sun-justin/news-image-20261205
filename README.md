# Saturday 5 December 2026: 41 dated stories, 9 regions — Bitcoin below $50,000, Reko Diq hostages, Bolton jailed

[![make.fun](https://img.shields.io/badge/make.fun-news--image--20261205-blue)](https://make.fun/competitions/news-image-20261205?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261205)
[![reward](https://img.shields.io/badge/reward-%24100-green)](https://make.fun/competitions/news-image-20261205?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261205)
[![top 50](https://img.shields.io/badge/top-50-orange)](https://make.fun/competitions/news-image-20261205?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261205)

A single 1024x1024 broadsheet image that sums up Saturday 5 December 2026 in
one page: **41 dated stories across 9 regions**, every one of them real and
checkable against the day's reporting.

The lead story is Bitcoin crashing below $50,000 for the first time since
August 2024, touching $48,264 as a vague NSA warning about AI and quantum
computing spooked holders — down more than 60% from its peak near $126,000.
Alongside it: hostages seized at Barrick's Reko Diq copper-gold mine in
Balochistan, John Bolton sentenced to 6 months for keeping classified diary
notes, the Supreme Court clearing a Saturday firing squad at Fort Hood, the
world chess championship still led 5.5-3.5 by Sindarov, a winter storm
flooding 20,000 tents in Gaza, and the SEC suing chess chief Timur Turlov
for a $4bn fraud.

## What is on the page

- 41 dated stories, 9 regions, 13 numbered cards — each with place, tag,
  UTC time, headline, body and named sources
- Bitcoin lead chart: all-time high $126.0K, 200-day average $73.3K,
  50-day average $67.7K, Friday low $48.3K
- Numbered world map with 13 pins matching the 13 cards
- UTC timeline of the day's breaking news
- Stats strip: $48,264 BTC low, 6 months Bolton term, 5.5-3.5 chess lead,
  20,000 tents flooded, 2,700 Nepal displaced, $4bn Turlov owed
- Markets strip from the Friday 4 December closes: Nasdaq 24,187 -2.4%,
  S&P 7,297 -1.5%, Dow 50,761 -0.8%, gold 3,817 +1.2%, WTI 83.06 -1.5%
- Region breakdown, DATE CHECK box (older stories deliberately left out),
  and a HOW SURE legend (OFFICIAL / CONFIRMED / REPORTED / CLAIM)

## Run

```bash
python3 main.py
# or: ENTRY_OUT=entry.png python3 main.py
```

Python 3 standard library only — no third-party packages, no network at
runtime. The image is drawn in code with a hand-built vector font and a
pure-Python PNG writer, so it renders identically on any machine. Running
`main.py` twice produces a byte-identical PNG.

## Sources

Bitcoin: WSJ, Decrypt, CoinDesk, CoinMarketCap. Reko Diq: Reuters, Barrick,
PICSS, AP. Bolton: AP, NPR, Reuters. Fort Hood: AP, CNN, Military Times.
Chess: Chess.com, The Hindu, Reuters. Beirut: Al Jazeera, Lebanese Army, AP.
Gaza: ABC News, Gaza Media Office, WHO. Vance / Iran: Axios, Reuters, AP.
Lagarde: WEF, Reuters, Xinhua. Nepal: IOM, UN News, AP. Turlov: SEC,
Bloomberg, Reuters. Cricket: Cricbuzz, BCCI, Jagran. Kolkata: NDTV, Mirror
Now, Times of Bengal.

---

Built for [make.fun](https://make.fun/?ref=1z18vzyj&utm_source=github&utm_medium=readme&utm_campaign=news-image-20261205) — competition `news-image-20261205`.
