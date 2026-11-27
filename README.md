# vulcan-guide

Small TV guide files for Vulcan for Roku, made from the free XMLTV guides at
[iptv-epg.org](https://iptv-epg.org) (US and UK). The Roku can't read the full guides
(the US one is about 500 MB), so this builds a trimmed copy every 6 hours:

- `us/keys.json`, `gb/keys.json`: channel-name keys to channel files
- `us/ch/<channel>.json`, `gb/ch/<channel>.json`: listings from 1 hour ago to 24 hours ahead,
  as `[start, stop, title, description]` (Unix seconds)
- `status.json`: when it last ran and how many channels each guide had

Published with GitHub Pages at `https://aotjlgit.github.io/vulcan-guide/`.
Nothing personal is stored here: no logins, no channel lineup, no device details.

`match.py` holds the name rules; the Roku app uses the same rules. Change both together.
