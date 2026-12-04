# Lloyds finance tracker

A budgeting app for Android, written entirely in Python. You log what comes in and what goes out, and it shows where your money went, whether you're on track for the month, and which categories are eating your budget. It installs like any other app, and nothing leaves the phone.

<p align="center">
  <img src="docs/screenshots/home.png" width="200" alt="Home screen in dark theme">
  <img src="docs/screenshots/activity.png" width="200" alt="List of transactions">
  <img src="docs/screenshots/edit.png" width="200" alt="Editing a transaction">
  <img src="docs/screenshots/light-theme.png" width="200" alt="Home screen in light theme with a purple accent">
</p>

---

## Why I made it

I've banked with Lloyds for a while and I use the app most days, so I wanted to understand what goes on behind something like that: how money is stored, how it's checked, and how you turn a long list of numbers into something a person can understand at a glance.

It also brings together the things I've enjoyed most so far. I've built Python apps before (calculators and a CSV-to-graph tool). I've done graphic design as part of my ICT diploma. And I like working with numbers. This project uses all three.

It's not trying to be a real bank. It's a single-person tool for keeping track of your own spending, and it's the biggest thing I've built so far.

*This is a personal project. It isn't made by, linked to or endorsed by Lloyds Banking Group.*

## What it does

- **Monthly overview.** How much you have left, a progress bar against your budget, and a line telling you whether you're on track for how far through the month you are.
- **Where it went.** A ring chart of spending by category and a bar chart of spending by day, both drawn with Kivy's graphics instructions rather than a chart library.
- **Category limits.** Give "Food" a £150 limit and the home screen shows how close you are, turning red if you go over.
- **Activity.** Every transaction, filterable by month, category or a search word. Tap any of them to edit or delete it.
- **CSV import and export.** Every row of an import is checked before anything is saved. If one line is wrong, nothing goes in, and you're told exactly which line to fix.
- **Make it yours.** Rename the app, change the currency, switch between light and dark, pick an accent colour, and set your own categories with their own colours.
- **Demo data.** One button fills the app with three months of realistic example spending, so there's something to look at straight away.

## Built for a folding phone

I use a Samsung Galaxy Z Fold 7, which has a tall, narrow cover screen and an almost square inner screen, and the app can move between the two while it's open. So the layout is never worked out once at startup. It listens for the window changing size and rebuilds the page: one column on the cover screen, and two columns side by side when the screen is wider than 600 dp.

<p align="center">
  <img src="docs/screenshots/inner-screen.png" width="420" alt="Two-column layout on the inner screen">
</p>

All sizes use `dp` and text uses `sp`, so everything stays the right physical size on a high-resolution screen. Buttons and text boxes are at least 48 dp tall, so they're easy to hit with a thumb.

## Installing it on a phone

The APK is built for free on GitHub's servers, using the workflow in `.github/workflows/build.yml`. Every time code is pushed, Buildozer packages Python, Kivy and the app into a debug APK.

1. Open the repository's **Actions** tab and wait for the latest run to finish. The first build takes about 15 to 25 minutes.
2. Open the finished run, download the **apk** artifact (it's a zip) and unzip it to get the `.apk` file.
3. On a Samsung phone, turn off **Auto Blocker** first: Settings > Security and privacy > Auto Blocker > Off. You can turn it back on afterwards.
4. Open the `.apk` from My Files, allow your browser or file manager to install unknown apps when asked, and tap **Install anyway** if Play Protect warns about an unknown app.

## Running it on a computer

You need Python 3.10 or newer:

```
pip install -r requirements.txt
python main.py
```

It opens in a window shaped like the Fold's cover screen. Drag the window wider than 600 pixels and the layout switches to two columns, just as it does when the phone unfolds.

## How it's put together

| File | What it does |
|---|---|
| `main.py` | The interface: every screen, the charts and the navigation, built with Kivy. |
| `storage.py` | The `Ledger` class. Creates the SQLite database (transactions, categories and settings) and does all the saving and loading. |
| `forms.py` | Checks everything the user types before it's saved. |
| `money.py` | Turns what you type, like `£12.50`, into a number the database can store safely, and back again. |
| `reports.py` | Works out the totals, category breakdown, daily figures and the budget message. |
| `csv_tools.py` | Checks CSV files row by row and writes them back out. |
| `demo.py` | Creates the example data. |
| `buildozer.spec` | The Android build settings. |
| `tests/` | Automated tests for everything except the screens. |

Only `main.py` uses Kivy. The other files are plain Python with no interface code in them, so the logic can be tested on its own and would work behind a different interface.

## A few decisions worth explaining

**Money is stored in pence, not pounds.** Computers can't store some decimals exactly, so 0.1 + 0.2 comes out as 0.30000000000000004. That's fine for most things but not for money. Storing £12.50 as the whole number 1250 means the totals always add up exactly.

**Imports are all or nothing.** If a 200-row CSV has one bad date on line 147, it would be easy to import the other 199 and move on. But then the ledger wouldn't match the file, and you might not notice. Instead, every row is checked first, and the file is saved only if all of them pass. It's the same idea as a bank transfer: it either happens completely or not at all.

**The logic is kept apart from the interface.** This started life as a web app. When I rebuilt it as a native Android app, the money handling, checks, reports and CSV code carried over unchanged, and only the screens were rewritten. That's the payoff of keeping each file to one job.

**Everything that comes in gets checked.** Amounts, dates, colours, names and imported files are all validated before they go near the database. All the checks run, not just the first one that fails, so you see every problem at once. Database queries use placeholders instead of gluing text together, which protects against SQL injection.

## Testing

There are 22 automated tests covering the money conversions, the form checks, adding, editing and deleting transactions, the filters, the budget message, and CSV import and export, including a check that a broken file imports nothing. To run them:

```
pip install -r requirements-dev.txt
python -m pytest
```

I also tested the screens by running the app at the Fold 7's cover and inner screen sizes, and by resizing the window while it was open to check the layout switches cleanly.

## What it doesn't do (yet)

I wanted to be clear about the limits, because this is a personal tool and not a banking system:

- **There's no login.** It's built for one person on one phone.
- **It doesn't connect to a real bank.** Everything is entered by hand or imported from a CSV.
- **CSV files live in the app's private storage.** Android doesn't let other apps see that folder, so importing and exporting is much more useful on a computer than on the phone for now.
- **No recurring payments.** Things like a monthly phone bill have to be added each month.

If I kept working on it, I'd add a proper file picker and a share button for CSV files, then recurring transactions, then savings goals.

## About this project

I built this with help from an AI assistant, and I've gone through every file so I can explain how each part works and why it was done that way.
