# Docking applet improvement backlog

This backlog covers all 68 applets in the catalog and the disabled Reddit applet.
It comes from a source review of the applets and their platform backends.

Work through Step 1 in order. Each checkbox can be picked up separately. Later
steps group changes by the kind of work they need. Check off an item once its
user-facing behavior has been verified. See the project guidance for tests,
translations, and native checks. [Development guide](DEVELOPMENT.md)

## Step 1. Prevent mistakes and shorten common actions

- [x] Teach **Unit Converter** to read and display decimals and grouping
  according to the user's locale. It previously removed commas, turning
  `1,5` into `15`. Verify that numbers can be copied back into the input in
  decimal-comma and decimal-point locales. Reject malformed grouping.
  [Number parsing](../docking/applets/unitconverter/applet.py#L344)
- [x] Have **Drag Share** confirm the selected filename and upload destination
  before sending. Drops previously uploaded the first eligible file immediately.
  Verify that Cancel sends nothing and that a multi-file drop clearly identifies
  which file would be sent.
  [Drop handler](../docking/applets/dragshare/applet.py#L107)
- [x] Make **USB Watch** show the outcome of safe removal. Surface busy and
  other failures, which previously appeared only in the log. Verify that a
  successful single-volume unmount reads **Unmounted**. Reserve **Ejected**
  for a successful drive or media eject.
  [Removal callbacks](../docking/applets/usbwatch/applet.py#L162)
- [x] Let **RSS** mark one headline read from a row action and the keyboard,
  without opening the browser. Verify that other items stay unread and that
  the dock badge updates after the change is saved.
  [Read actions](../docking/applets/rss/applet.py#L238)
- [x] Let **Screenshot** use Full Screen, Window, or Region for its primary
  click and pinned shortcut. Use Full Screen for existing preferences. Test
  the configured action from the dock and the shortcut on supported backends.
  [Capture actions](../docking/applets/screenshot/applet.py#L152)

## Step 2. Make everyday controls easier to use

- [x] Expand **Applications** search to match generic names, descriptions,
  and keywords, so `image editor` finds an app by purpose. Rank display-name
  matches first and reuse the metadata available to Global Search.
  [Launcher filter](../docking/applets/applications/applet.py#L398)
- [x] Give **Desktop** feedback when the current session cannot toggle the
  desktop or when the backend reports a failure. Treat a queued request as
  pending where the backend only reports acceptance.
  [Desktop action](../docking/applets/desktop/applet.py#L76)
- [x] Add **Clear Command History** to **Run Application** so users can erase
  retained commands that contain private paths or arguments.
  [History save](../docking/applets/runcommand/applet.py#L126)
- [x] Let **Bookmarks** edit or remove a single entry. The current menu can
  launch or add entries and clear the whole list.
  [Bookmark menu](../docking/applets/bookmarks/applet.py#L74)
- [x] Add a keyboard-accessible delete action for one **Checklist** row.
  Identify the item independently of its text so duplicate labels work.
  [Checklist actions](../docking/applets/checklist/applet.py#L193)
- [x] Let **Clippy** remove one entry from its session history. A history-only
  removal should leave the current system clipboard contents intact.
  [History menu](../docking/applets/clippy/applet.py#L158)
- [x] Add **Copy RGB** to **Color Picker** using the channels from the last
  sample. The current menu supports copying hex.
  [Color Picker menu](../docking/applets/colorpicker/applet.py#L107)
- [x] Add **Copy Note** to **Quick Note** so users can copy the full text from
  the menu alongside Edit and Clear.
  [Quick Note menu](../docking/applets/quicknote/applet.py#L73)
- [x] Add **Open Containing Folder** to **Recent Files** for local documents.
  It helps users locate them when several entries have the same filename.
  [Recent Files entries](../docking/applets/recentfiles/applet.py#L113)
- [x] Give **URL Shortener** a **Copy Last Short Link** action for the last
  successful result in the current session, even after the dialog closes.
  [Result controls](../docking/applets/urlshortener/applet.py#L102)
- [x] Add **Copy IP Address** to **Network** for the selected interface. The
  menu already displays the available address in a disabled row.
  [Network menu](../docking/applets/network/applet.py#L95)
- [x] Have **Trash** report which files failed when a batch is dropped onto
  it. The applet previously reported only whether any item moved.
  [Unix batch handling](../docking/applets/trash/implementations/unix/backend.py#L324) and
  [Windows batch handling](../docking/applets/trash/implementations/windows/backend.py#L183)
- [x] Make **Window Killer** confirm the selected window by title before
  force-closing it and surface errors afterward. Cover the overlay and
  compositor-owned selection paths.
  [Window selection](../docking/applets/windowkiller/applet.py#L144)
- [ ] Make **Cam Shield** show whether lock or unlock succeeded. Keep ongoing
  capture visible when a lock blocks new sessions and an existing capture
  continues.
  [Camera action handler](../docking/applets/camshield/applet.py#L245)
- [ ] Make **Mic Shield** report when mute or unmute could not be verified.
  Its backend already checks the resulting state.
  [Mute handler](../docking/applets/micshield/applet.py#L229)
- [ ] Confirm log out, restart, and shutdown from **Session** on paths that
  execute immediately. Reuse desktop confirmation where it already exists.
  [Session menu](../docking/applets/session/applet.py#L71)

## Step 3. Extend the applets with the data they already have

- [ ] Give **Search** a **Try a Query** menu with editable examples for
  calculations, time zones, and conversions.
  [Search applet](../docking/applets/search/applet.py#L43)
- [ ] Give **AI Usage** a seven-day view of estimated cost and tokens by
  provider. Use calendar dates so days without usage still appear.
  [Usage display](../docking/applets/aiusage/applet.py#L253)
- [ ] Keep a short session history in **Calculator** so users can select a
  previous expression or result to reuse.
  [Calculation handler](../docking/applets/calculator/applet.py#L173)
- [ ] Add optional week numbers to the shared **Calendar** month grid that
  Clock also opens.
  [Calendar popup](../docking/applets/calendar/applet.py#L42)
- [ ] Show one named secondary time zone in the **Clock** tooltip, with
  local time continuing to drive the clock and its alarms.
  [Clock tooltip](../docking/applets/clock/applet.py#L77)
- [ ] Let **Pomodoro** wait for the user to start the next work or break
  phase. Offer this as an option alongside the current automatic transition.
  [Phase transitions](../docking/applets/pomodoro/state.py#L130)
- [ ] Add **Extend by 15 Minutes** to an active timed **Caffeine** session.
  Extend the countdown while keeping the saved duration preset for next time.
  [Duration handler](../docking/applets/caffeine/applet.py#L136)
- [ ] Add a **Caps Lock Only** display mode to **Caps Lock** for users who
  leave Num Lock on and want the icon to convey only Caps Lock state.
  [Indicator labels](../docking/applets/capslock/state.py#L34)
- [ ] Give **Notifications** a keyboard-accessible list of recent
  notifications from its existing bounded session history. Today users
  scroll through one tooltip entry at a time.
  [History navigation](../docking/applets/notifications/applet.py#L160)
- [ ] Keep a short **Speedtest** history with dates, servers, and measurements
  so users can compare runs. The applet currently saves the latest result.
  [Result storage](../docking/applets/speedtest/state.py#L155)
- [ ] Add **Reset Gap Width** to **Separator** so users can experiment with
  spacing and quickly restore the default.
  [Separator menu](../docking/applets/separator/applet.py#L125)
- [ ] Add a 30-minute sleep timer to **Ambient**. Cancel it when playback is
  manually stopped or the applet is removed.
  [Playback controls](../docking/applets/ambient/applet.py#L133)
- [ ] Roll **Today** over at local midnight in **Desk Presence**. Preserve
  existing UTC aggregates, which cannot be accurately redistributed into local
  calendar days.
  [Daily tracking](../docking/applets/deskpresence/applet.py#L149)
- [ ] Offer an optional daily count of logged drinks in **Hydration**. Count
  the existing user action that acknowledges a drink and refills the timer.
  [Hydration click](../docking/applets/hydration/applet.py#L119)
- [ ] Add a reduced-motion option to **Pet** that suppresses the CPU-spike
  bounce while keeping the mood indicator.
  [Pet animation](../docking/applets/pet/applet.py#L109)
- [ ] Let **Plant Care** users set the last completed date for a care task.
  Newly enabled schedules currently start from today.
  [Care schedule editor](../docking/applets/plantcare/applet.py#L554)
- [ ] Add **Snooze 5 Minutes** to **Stretch Coach** when a stretch is due.
  Prompt again after the snooze while retaining the configured interval.
  [Reminder state](../docking/applets/stretchcoach/state.py#L210)
- [ ] Offer **Open Cached Image** in **Astronomy Picture of the Day** for
  offline viewing, when the image already used for the icon exists locally.
  [Cached artwork](../docking/applets/apod/applet.py#L89)
- [ ] Add **Convert Amount** to **Currency FX** for the displayed pair using
  its current rate and timestamp. This can follow other changes because
  Global Search already handles conversions.
  [Currency menu](../docking/applets/currencyfx/applet.py#L187)
- [ ] Add a headline list to **Hacker News** so users can jump directly to
  a loaded story by title, with comment counts visible.
  [Headline menu](../docking/applets/hackernews/applet.py#L163)
- [ ] Add **Copy Current Track** to **Last.fm** with artist and title for
  both Last.fm and Libre.fm.
  [Track menu](../docking/applets/lastfm/applet.py#L138)
- [ ] Use **Moon**'s offline phase model to show approximate dates for the
  next new moon and full moon.
  [Offline phase model](../docking/applets/moon/offline.py#L39)
- [ ] Add **Copy Feed URL** to **News** so a reader can subscribe to the
  selected publication in RSS.
  [News source selection](../docking/applets/news/applet.py#L249)
- [ ] Let **Quote** save quotes to a short local favorites list for later
  browsing.
  [Quote menu](../docking/applets/quote/applet.py#L94)
- [ ] Show a session score in **Random Trivia**. Count answered questions
  and exclude skipped questions from the total.
  [Answer handling](../docking/applets/trivia/applet.py#L134)
- [ ] Add **Previous Event** to **Today in History** so users can go back
  after overshooting.
  [Event menu](../docking/applets/todayinhistory/applet.py#L94)

## Step 4. Add features that depend on platforms and providers

### Desktop and hardware

- [ ] Show open-window counts in **Workspaces** where the backend can
  associate windows with workspaces.
  [Workspace menu](../docking/applets/workspaces/applet.py#L169)
- [ ] Give **Battery** an optional low-accessory badge for connected mice,
  keyboards, and headsets when a known charge level is low and the device is
  discharging.
  [Battery tooltip](../docking/applets/battery/applet.py#L93)
- [ ] Add a time-limited **Scan Now** action to **Bluetooth** for users who
  disable continuous discovery. End only the scan Docking started.
  [Discovery handling](../docking/applets/bluetooth/applet.py#L561)
- [ ] Give **Brightness** a keyboard-accessible level control that snaps to
  supported values for the selected display. Reuse the per-display write checks.
  [Brightness controls](../docking/applets/brightness/applet.py#L110)
- [ ] Show free and total capacity for local drives in **Devices**. Fetch
  the values off the GTK thread and scope the first version to local storage.
  [Devices stack](../docking/applets/devices/applet.py#L102)
- [ ] Add **Switch Back to Previous Layout** to **Keyboard Layout**. Track
  the previous confirmed layout in the relevant input context.
  [Layout controls](../docking/applets/keyboardlayout/applet.py#L132)
- [ ] Add an **Active Player** selector to **Music** so users can choose
  which running session gets playback controls. Verify behavior when the
  chosen session closes, and retain automatic selection as an option.
  [Player selection](../docking/applets/music/implementations/unix/backend.py#L1020)
- [ ] Add timed Performance mode to **Power Profiles**. Restore the prior
  profile on expiry if the active profile and power source still match the
  applet's change.
  [Profile menu](../docking/applets/powerprofiles/applet.py#L154)
- [ ] Implement CPU and memory readings in **System Monitor** on Windows.
  Keep the readings visibly unavailable until the backend has valid samples.
  [Windows backend](../docking/applets/systemmonitor/implementations/windows/backend.py#L21)
- [ ] Give **System Tray** a dock-icon attention mark for tray entries that
  explicitly request attention.
  [Tray icon](../docking/applets/systemtray/applet.py#L120)
- [ ] Let **Thermals** pin a named sensor to the icon on backends that expose
  individual readings. Use the hottest reading by default.
  [Thermal snapshot](../docking/applets/thermals/state.py#L79)
- [ ] Add a keyboard-accessible **Volume** slider with a percentage readout
  using the mixer's existing absolute-level control.
  [Volume controls](../docking/applets/volume/applet.py#L120) and
  [mixer interface](../docking/applets/volume/backend.py#L9)

### Services, alerts, and location data

- [ ] Add **Hide Message Previews** to **Telegram** desktop notifications.
  Use a generic alert while keeping the unread badge and click-to-open behavior.
  [Notification bridge](../docking/applets/webapp/implementations/unix/notifications.py#L48)
- [ ] Surface **WhatsApp** download completion and failures in the Unix web
  view. Offer **Show in Folder** for a successfully saved file.
  [Download handler](../docking/applets/webapp/implementations/unix/backend.py#L501)
- [ ] Show a named desktop alert for **Alarm**, with **Snooze** and **Dismiss**
  where supported. Keep the existing beep and dock urgency where actionable
  notifications are unavailable.
  [Alarm expiry](../docking/applets/alarm/applet.py#L141)
- [ ] Give **Cert Watch** an opt-in alert when a certificate first becomes
  critical. Use the existing threshold and confirm that repeated refreshes
  of the same certificate do not send repeated alerts.
  [Expiry warning](../docking/applets/certwatch/applet.py#L274)
- [ ] Add an on-demand **Stopped Containers** submenu with **Start** to
  **Docker**. Keep the main badge focused on running containers.
  [Container query](../docking/applets/docker/state.py#L53)
- [ ] Add **Send Link** to **KDE Connect** for a confirmed recipient. Verify
  sharing support with a paired, reachable device before offering the action.
  [Sharing backend](../docking/applets/kdeconnect/backend.py#L240)
- [ ] Offer searchable presets for common coins in **Crypto**. Keep manual
  entry available for other assets.
  [Asset form](../docking/applets/crypto/applet.py#L398)
- [ ] Offer city-local times in **Sunrise** for remote locations. Associate
  an IANA time zone with the city's coordinates and verify daylight-saving
  transitions.
  [Sunrise display](../docking/applets/sunrise/applet.py#L99)
- [ ] Show the next few hours of rain chances in **Weather**. Verify provider
  support and label the forecast times in the selected city's time zone.
  [Forecast request](../docking/applets/weather/api.py#L347)

## Deferred

- [ ] Keep **Reddit** disabled and retain saved pins and preferences until a
  dependable source supports the existing Hot, New, Top, and Rising feeds.
  Verify those modes before re-enabling it.
  [Catalog exclusion](../docking/applets/__init__.py#L60)
