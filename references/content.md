# Content: what goes in, and what stays out

## Choosing apps

The curated lists in `scripts/menu_data/sources/` came from Flathub, apt and hand-picked sources, each reviewed
against these rules:

- **Free licence**, or free-of-charge proprietary made for children (Endless Network's games).
- **OARS content rating**: no chat or user-to-user messages, purchases, gambling, sex, drugs, or realistic
  violence. Cartoon or fantasy violence up to "moderate" only. `content/find_all_kids.py` applies this filter
  to every Flathub Game/Education/Science app.
- **No war themes** (Robocode dropped), no public servers (Mindustry skipped), game lobbies blocked.
- **Would a real child of this age use it?** Drop flashcard makers, admin-like tools, and anything that needs
  reading for a 6-year-old.
- **It must open and close cleanly** in the hang test (phase 6). Drop what doesn't. Drops are recorded in
  `overrides.json` → `drop`, so a later sweep doesn't bring them back.

The result was about 1,100 entries in 30 subject folders:
- Little Kids; Maths Counting, Sums, Fractions & Geometry, and Simulations;
- Logic and Shape puzzles, Memory, Reading, Words, Typing;
- Physics, Chemistry & Biology, and their simulations; Space; Geography; History;
- Building, Strategy, Coding, Music, Art;
- Board, Racing & Sports, Platform & Adventure, Arcade;
- Offline Library, School Videos, Learning Websites (online).

There are not "thousands" of good open-source learning games. All of them together are about 15 GB. Only
video and library content fills a large disk. Say so to the parent instead of padding.

## Offline library (Kiwix, served by kiwix-serve)

These 65 collections were used. Choose by age and language:
- **Reference:** Wikipedia (full English maxi, Simple English, Hindi, Marathi), Vikidia (for children),
  Wiktionary, Wikibooks, Wikisource, Wikispecies, Women in History.
- **Stories and books:** Book Dash and African Storybook (picture books), Project Gutenberg (children's
  fiction plus the LCC subject sets: science, history, geography, art, literature, technology), VOA
  Learning English.
- **Video:** TED-Ed, Crash Course, 27 TED topic collections (kids, science, history, AI...), NASA Astronomy
  Picture of the Day.
- **Maths and science:** PhET simulations (also 128 menu entries via `library-open phet_en_all
  <sim>_en.html`), Math Stack Exchange, LibreTexts, Open Textbook Library, Encyclopédie de l'environnement.
- **Other:** Mutopia and Chopin sheet music, the Python manual, iFixit repair guides, an **offline world map**
  (`maps_en_all`, 78 GB).

Download from download.kiwix.org with the `.meta4` links (aria2 verifies the checksums). Skip collections that
overlap.

## School lessons

- **Board first.** Use only the child's own board, class and medium. A state-board child gets nothing from
  CBSE/NCERT or US curriculum (Khan Academy, Kolibri channels for another board).
- **India (DIKSHA):** `diksha_dl.py "Class N"` with the state's DIKSHA framework. It keeps items that are CC
  on DIKSHA and, for YouTube-hosted ones, CC on YouTube too. Video is H.264 at up to 720p, which old Intel
  graphics decode in hardware. About 40 % of items are unavailable, restricted or not CC.
- `lesson_page.py FOLDER TITLE` makes an index page per folder (subject → chapter → lesson). Link the pages
  from the menu ("School Videos") and the desktop.
- For other countries: the same pattern with any CC-licensed source (Khan Academy only where it matches the
  curriculum).

## Content packs (optional, they fill the disk usefully)

`scripts/content/` has one script per pack:
- SuperTuxKart add-ons (about 40 karts; all tracks);
- 18 Luanti games, each with its own offline world;
- a Mesecons circuits world for Minecraft-style learning;
- Gaia Sky data packs (no texture packs);
- Stellarium star catalogues 4–8.

## Removed on purpose (decided with the parent)

- Mint's Matrix chat web app; Hypnotix (2,000 unfiltered TV channels); Anki and BlueJ (save data, ignored
  the red dot); Kolibri, Endless Key and Khan Academy (wrong board).
- Old School RuneScape and similar online games: no.
