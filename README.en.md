<p align="center">
  <img src="assets/app-icon.png" alt="829 Petroleum and Natural Gas Engineering Memory Plan icon" width="180">
</p>

# 829 Memory Plan

[简体中文](README.md) ｜ **English**

829 Memory Plan is a Windows desktop recall tool for the Petroleum and Natural Gas
Engineering Comprehensive (829) exam. It organizes 369 questions, 3,301 handcrafted
cloze blanks and 36 formula or diagram images into active recall, spaced repetition
and mistake-review workflows. It also includes 344 objective questions from real
exams, mock papers and textbook-based supplements.

> Current version: **1.5.0**. Only the Windows x64 installer is published;
> there is no web or portable build.
>
> This English translation is provided for convenience; the Chinese
> [README](README.md) is the primary version.

## Features

- Handcrafted cloze: every answer range comes from the manual Excel master, with no
  dependency on Markji private characters or special fonts.
- Equal-width masking: each mask uses the layout width of the original answer, so
  Chinese, English, numbers and formulas stay aligned with the source text.
- Mnemonic recall: mnemonics are kept as `mnemonic` semantic blanks instead of being
  removed as garbled text or fixed hints.
- Knowledge categories: filter by definition, classification, condition, mechanism,
  effect, result, formula, value, mnemonic, list and example.
- Per-blank reveal: in cloze mode you can reveal a single mask instead of the whole
  question at once.
- Cloze book: lays out all 369 questions as a browsable card book. Click a line to
  reveal one blank at a time; search the stem or answer, filter by chapter, and
  show/hide one question or the whole book. Reveal progress is saved per player,
  which makes it suitable for a free pass over the bank outside the spaced queue.
- Objective quiz: 344 true/false and single-choice questions (including 150
  textbook-based supplemental questions). Filter by paper or type, practice in order
  or randomly, or drill only wrong answers. Each answer immediately shows correctness,
  the correct answer, the textbook evidence and notes; wrong answers are recorded
  automatically and progress is saved per player.
- Image recall: image blocks with formulas or diagrams are masked first and revealed
  on click.
- Two practice modes: switch between "cloze" and "full question".
- One-screen review: the review page fills the window height so the stem, progress and
  the "Again / Hard / Good" buttons stay on one screen. The question card takes all
  space between the header and action bar and only scrolls when it is taller.
- Keyboard shortcuts: Space reveals the answer, then 1/2/3 select Again / Hard / Good;
  shortcuts are printed on the buttons.
- Daily target: before the first session of the day, set "How many questions today?",
  either by typing or with the up/down controls.
- FSRS scheduling: the three self-ratings dynamically estimate memory stability and the
  next review date.
- Science-based daily queue: due questions are ranked by forgetting risk, overdue days,
  past lapses and A/B/C priority, then new questions fill the remaining quota.
- Library management: filter by all, not started, learning and mastered; search by
  number or text; the current filter is restored when you come back.
- Chapter labels: both the review page and the question list show the question's chapter.
- Priority and mistake book: set A/B/C priority for each question; lapses enter the
  mistake book automatically.
- Study stats: started, mastered, total reviews, self-rated accuracy and the last
  30 days of activity.
- Multi-player saves: create a player name and avatar on first launch, then enter
  directly from the avatar or add another player.

## Objective quiz

Quiz data lives in `public/data/objective-questions.json` and contains 344 questions:

| Paper | True/false | Single choice | Notes |
| --- | ---: | ---: | --- |
| 2025 real exam | 30 | 30 | Complete |
| 2024 real exam | 40 | 34 | Choice questions 14, 24 and 38–40 are missing stems/options in the scanned paper, and question 8 has defective options; not reconstructed or included |
| 2025 mock paper | 30 | 30 | Complete |
| Textbook supplements | 75 | 75 | Written from the textbook, covering all six study units; every question includes textbook evidence |

- Answers follow the textbook `专业课资料/_工具/_教材原文.txt`; every question includes
  an `evidence` quote from the textbook, shown immediately after answering. Handwritten
  marks in the source materials are reference only, not grading authority.
- The 2023 real exam has answer analysis only, without complete stems/options, so it
  could not be reconstructed and is not included. The 1998–2013 papers contain no
  objective questions.
- True/false answers use `√/×`; single-choice answers use `A/B/C/D`. Wrong answers are
  saved per player and can be drilled separately.

## Learning flow

1. Pick an existing player on the launch screen, or create a new player save.
2. Enter how many questions you want to study today, then start the daily session.
3. Recall actively from the stem and masks; reveal a single blank or image when needed.
4. Click "Check answer", then choose Again / Hard / Good based on actual mastery.
5. The queue first picks the highest-risk due questions, then fills with new questions,
   mixing chapters and short/long questions to reduce fatigue.

| Rating | Scheduling rule |
| --- | --- |
| Again | Lower memory stability and record a lapse; the question returns after 3 questions in this session |
| Hard | Grow stability conservatively with a shorter next interval |
| Good | Grow stability using the FSRS Good rating; mark as mastered after reaching the stability threshold |

## Player saves

The app uses no username/password or cloud sync. Each player's study progress,
priorities, daily target, history and settings are stored in the local Electron data
directory:

```text
%USERPROFILE%\829-memory-data
```

- Installing a new version, changing the install location or uninstalling does not
  delete this directory.
- On first launch of a new version, the app scans `%APPDATA%\829-memory` and old saves
  in Windows app containers, then migrates them to the fixed directory above.
- On startup the app scans existing player data and can restore a player entry when
  progress exists but the player index is missing.
- When upgrading from the old 372-question bank, duplicate question records are removed
  and the remaining numbers are shifted to continuous 1–369.
- "Plan settings" can export one player's JSON backup and import a backup to restore
  progress.

Before changing computers, reinstalling Windows or manually clearing `%APPDATA%`,
export a JSON backup in the app first.

## Question bank structure

The runtime bank is `public/data/questions.json`, currently schema version v6.

- `id`: continuous question number shown in the app, currently 1–369.
- `sourceId`: original question number in the manual Excel, used for textbook
  proofreading and decoupled from save keys.
- `chapter`: divided by the five parts of the *Knowledge Summary* (Part 4 is split into
  two study units, 上/下, following the original text); `number` is the study-unit
  index, `label` is the display label such as "第一部分 / 第四部分（上）", and `title`
  is the chapter name (including the textbook chapter annotation).
- `category` / `knowledgeTypes`: the primary knowledge type and all knowledge types.
- `blocks`: body text, images, separators and spacers in original order.
- `clozes`: character ranges inside paragraph blocks, tagged as `keyword`, `formula`,
  `value` or `mnemonic`.

The bank no longer stores blanks as fixed-length underscores or formulas as private-use
characters. Question text can be copied normally, and blanks, search, export and save
migration all use the same structured data.

## Manual bank maintenance

The editing master is `829题库.xlsx` in the repository root. In the "manual cloze"
sheet, mark complete answers with half-width square brackets:

```text
孔隙与喉道直径的比值
改为
[孔隙]与[喉道][直径]的比值
```

After editing, import it:

```powershell
py -3 -m pip install openpyxl
py -3 tools/import_manual_questions.py
py -3 tools/audit_question_bank.py
pnpm test
```

To regenerate a review template without preset blanks from the current JSON:

```powershell
py -3 tools/export_question_bank_xlsx.py
```

The importer checks blank counts, image placeholders, bracket pairing, empty answers,
knowledge types and continuous numbering for each question. After removing duplicates
it keeps `sourceId` and generates continuous `id` values for the app.

## Single-file cloze export

`tools/export_cloze_html.py` exports the bank as a standalone single-file HTML that
needs no network or installation. Open it in a browser and click an underline in the
text to reveal that answer; click again to hide it. It supports search, chapter filters,
jumping between questions and progress display, and stores revealed blanks in the local
browser. It can also generate two printable PDFs.

```powershell
py -3 -m pip install pillow
py -3 tools/export_cloze_html.py --pdf
```

Output goes to `挖空完整版/`:

- `829挖空完整版.html`: interactive single file with embedded formula images; works in
  mobile browsers.
- `829挖空完整版-空白练习版.pdf`: all 3,301 blanks masked, suitable for printing and
  handwriting.
- `829挖空完整版-答案对照版.pdf`: all answers shown, for checking.
- `使用说明.txt`: a short user guide.

PDF export requires Edge or Chrome; the script finds one automatically, or you can pass
`--browser` with a browser executable. Re-run after updating the bank.

## Installation

Download the latest Windows x64 installer from
[GitHub Releases](https://github.com/HZ-KMNO/829-petroleum-and-natural-gas-engineering-comprehensive-memory-plan/releases/latest):

```text
829-memory-plan-<version>-setup.exe
```

The installer supports choosing the install location and creates desktop and Start menu
shortcuts. The installed app does not require Node.js, pnpm or a local server.

## Development and testing

Source development requires Node.js and pnpm.

```powershell
pnpm install
pnpm dev
```

`pnpm dev` is for local development and debugging only, not a public release form.

Run automated tests and the production frontend build:

```powershell
pnpm test
pnpm build
```

Build the Windows NSIS installer:

```powershell
pnpm desktop:build
```

The current build output is:

```text
desktop-app-v1.5.0/829-memory-plan-1.5.0-setup.exe
```

`desktop-app-v*/` is a local generated directory and is not committed to Git. Publish
installers through GitHub Releases.

## Project structure

```text
.
├─ assets/app-icon.png            # README project icon
├─ electron/main.cjs              # Electron main process, resource protocol and fixed save path
├─ public/
│  ├─ data/questions.json         # v6 semantic cloze bank
│  ├─ data/objective-questions.json # 344 objective questions with textbook evidence
│  ├─ media/                      # formula and diagram images
│  └─ app-icon.*                  # app and Windows shortcut icons
├─ src/
│  ├─ components/                 # shared UI, question renderer and error boundary
│  ├─ pages/                      # player, daily review, library, cloze book, quiz, stats and settings
│  ├─ clozeBook.js                # cloze keys, filters and statistics helpers
│  ├─ objectiveQuiz.js            # quiz filtering, grading, wrong-answer and statistics helpers
│  ├─ profiles.js                 # player profile validation and recovery
│  ├─ scheduler.js                # queue and spaced-repetition rules
│  └─ storage.js                  # saves, backups and question-number migration
├─ tools/
│  ├─ export_question_bank_xlsx.py
│  ├─ export_cloze_html.py        # export single-file cloze HTML / printable PDFs
│  ├─ import_manual_questions.py
│  ├─ prepare_question_bank_110.py
│  ├─ audit_question_bank.py
│  └─ repair_local_save.mjs
├─ 829题库.xlsx                   # authoritative manually maintained source
└─ package.json
```

## Release checklist

A complete desktop release should include at least:

1. Confirm the `package.json` version matches the `desktop-app-v<version>` output directory.
2. Run `pnpm test` and `pnpm build`.
3. Build the NSIS installer, migrate an existing save to
   `%USERPROFILE%\829-memory-data`, and verify startup.
4. Check question counts, continuous numbering, blank counts and image references.
5. Upload only the installer to GitHub Releases; do not create Portable or web builds.

## Data and copyright

The app has no server and does not upload player names, study records or answers.
The question bank and textbook images in this repository were compiled from personal
study materials for learning and exchange only; do not use them commercially.
