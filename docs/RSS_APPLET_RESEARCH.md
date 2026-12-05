# RSS in the dock

Researched December 5, 2026.

The RSS Toolbox groups readers, feed generators, monitoring services, and
standards. For Docking, the closest precedent is a small control that signals
new headlines and hands off reading to the default browser. Docking's News
applet already browses one country-catalog publication at a time. RSS gives
people who bring their own subscriptions a combined unread inbox.
[RSS Toolbox](https://toolbox.rss.here.now/) · [Docking applet guide](APPLETS.md#news)

## What existing tools show

- Feed Key for Stream Deck displays the number of new items on one key per
  feed. Pressing the key opens the source website and clears its badge.
  The Plasma RSS Feeds widget lets readers open individual links in the
  browser. Docking combines a badge across feeds with individual headlines
  and explicit read actions.
  [Feed Key](https://hypercode.de/en/projects/stream-deck-plugins/#feed-key-for-stream-deck) ·
  [Plasma RSS Feeds](https://github.com/liujed/plasma-applet-rss-feeds)
- Feed Canary reports when a feed is missing or invalid. Docking shows a
  failed refresh on the subscription and keeps its last successful headlines
  available. Newsflash provides search, tagging, and service sync for users
  who want a full desktop reader.
  [Feed Canary](https://feedcanary.com/) · [Newsflash](https://apps.gnome.org/NewsFlash/)
- RSSHub and RSS-Bridge generate feeds for sites and services. A generated
  RSS or Atom feed can be pasted into Docking like a publisher's feed.
  [RSSHub](https://github.com/DIYgod/RSSHub) ·
  [RSS-Bridge](https://rss-bridge.github.io/rss-bridge/)

## Protocol choices

- HTML advertises feeds with `link rel="alternate"` and the RSS or Atom MIME
  type. Docking presents those links as choices when users paste a website.
  OPML stores portable subscription lists. Docking imports the feed URLs
  from nested outlines and previews the result before subscribing.
  [HTML feed discovery](https://html.spec.whatwg.org/multipage/links.html#rel-alternate) ·
  [OPML 2.0](https://2005.opml.org/spec2.html)
- RSS GUIDs are optional, and Atom IDs identify entries independently of
  their article URLs. Docking prefers those identifiers for unread tracking
  and falls back to the article URL. Conditional HTTP requests let it keep
  the current headlines when a server returns `304 Not Modified`.
  [RSS 2.0](https://www.rssboard.org/rss-specification) ·
  [Atom IDs](https://datatracker.ietf.org/doc/html/rfc4287#section-4.2.6) ·
  [HTTP conditional requests](https://www.rfc-editor.org/rfc/rfc9110.html#section-13)
