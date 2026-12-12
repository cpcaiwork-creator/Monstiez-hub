# MONSTIEZ HUB

An unofficial BABYMONSTER fan site: tour schedule with a countdown, releases, members, latest updates and your own notes.

- The site is `index.html`. GitHub Pages serves it from the `main` branch.
- Every day at 08:00 Taipei time, `.github/workflows/daily.yml` runs `scripts/update.py`. It reads the newest videos from the official YouTube channel and news from the official YG Japan site and saves them in `data/updates.json`.
- To add a Weverse, Instagram or news item by hand, add it to `data/manual.json`.
- Your ticks and notes are saved in your own browser.
