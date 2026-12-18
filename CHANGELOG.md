# Changelog

All notable changes to Yusri Household are listed here.

## [Unreleased]

## [1.0.8] - 2026-12-17

### Fixed

- A PIN typed with Arabic digits is now the same PIN as with Latin digits, whichever keyboard sets it or types it. A
  PIN saved earlier keeps working.

## [1.0.7] - 2026-12-15

### Security

- Calendar links for the phones are stored only as a hash, the way sign-ins and trusted devices already are. A backup
  of your data no longer carries a working calendar link for everybody in the house. A link already set up on a phone
  keeps working. Because the link cannot be read back, it is shown once when it is made - add it to the phone while it
  is on the screen - and *New link* issues a fresh one for a second phone or a lost link.
- A child can open only what Yusri was told to let them read; anything else is refused by the server. Nothing a child
  already uses has changed.
- The machine-readable list of what Yusri can do is no longer served to devices that have not signed in.

### Changed

- Shorter text where a phone cut it off: the search box on Purchases, and the German bin reminder.
- The German "Aufgaben" tile on Home no longer breaks in the middle of the word.

## [1.0.2] - 2026-12-14

### Fixed

- Asking about bins in Arabic no longer fails.
- Reminders, check-up and vaccination titles, notifications, calendar feeds, country names, the Home Assistant card and
  the AI server steps appear in all five languages.
- Yusri's routines get their pictures in French, Spanish and Arabic too. As in English and German, Home shows them with
  the sun button.
- The small tiles on Home wrap onto two lines on a phone, and the bins tile uses a shorter word in French, Spanish and
  Arabic.
- The Arabic name is written يُسري.

## [1.0.0] - 2026-12-14

The first public version.

- Receipts read by a model on your own computer, stock and a shopping list that fills itself.
- Family calendar and tasks, routines with stars, children's check-ups, bin days, contracts and spending.
- Ask Yusri in English, German, French, Spanish and Arabic. Nothing changes until you confirm.
- Runs offline on Mac, Linux or Windows; phones and tablets use the browser.
