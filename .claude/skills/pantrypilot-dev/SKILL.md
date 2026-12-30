---
name: pantrypilot-dev
description: Workflow for changing PantryPilot. Use for every bug fix, new feature, styling change, refactor or docs change in this repository, and when committing, merging, pushing or deleting its branches. Covers the temp-main branching rules, what needs the user's approval, and how to test in a real browser and check PDFs.
---

# Working on PantryPilot

`CLAUDE.md` describes the code. This skill describes how to work on it.

## Branch rules

- **`main` is off limits.** Never edit, commit to, merge into, push or reset `main` without asking the user first and getting a yes for that specific action.
- **`temp-main` collects finished work.** It is a stand-in for `main`. Never edit files directly on it.
- **Each fix or feature gets its own new branch, copied from `temp-main`.** This includes small changes and docs.

### Start

Do this before the first edit:

1. Run `git status -sb` and `git branch -a`. If there are uncommitted changes you did not make, ask what to do with them.
2. Get onto `temp-main`:
   - It exists locally: `git switch temp-main`. If it is behind `origin/temp-main`, run `git pull --ff-only`.
   - It exists only on GitHub: `git switch temp-main`, which creates a tracking branch.
   - It does not exist: `git switch -c temp-main main`. This copies `main` without changing it.
3. Create the work branch: `git switch -c <short-topic> temp-main`.

If you write a plan, name the work branch in it. Follow-up changes the user asks for before merging stay on the same branch.

### Finish

Stop after testing. Leave the work uncommitted, tell the user what to try, and wait. Do each of these only when the user asks for it:

| The user asks to | Do |
| --- | --- |
| Commit | Stage the changed files by name and commit on the work branch |
| Merge | `git switch temp-main && git merge <branch>`, then run the tests again |
| Delete the branch | `git branch -d <branch>`, never `-D` |
| Push | Push `temp-main` only |

A request for one step is not a request for the next. Merging does not include pushing. After each step, say which branch is checked out and what has not been pushed.

## Making changes

- Ask before building when a request can reasonably be read in more than one way, especially about layout, defaults, or what a PDF includes. Do not ask about details with an obvious answer.
- Look for the same problem on related pages. The Dashboard, Inventory, store and category pages share the item rows, modals and search bar, so a fix usually belongs in the shared code.
- Check phone width as well as desktop. On Grocery Lists the settings card goes above the lists on small screens.
- Do not rely on colour alone to show state; add a text label too.
- Add or update tests in `tests/test_app.py`. Update `CLAUDE.md` when behaviour it describes changes, and remove an entry from "Upcoming Feature Ideas" in `README.md` when it is done.
- Mention unrelated problems you notice, but do not fix them without asking.

## Testing

Run independent checks in parallel in one command, and keep each script to about a minute.

**Tests:** `python3 -m pytest -q`

**Browser:** for any change to templates, CSS or JavaScript, test in real Chrome. `scripts/browser.py` starts the app on a temporary database and drives headless Chrome, so the user's pantry in `instance/pantrypilot.db` is never used. Write the check in the scratchpad, not the repository:

```python
import sys
sys.path.insert(0, "/path/to/PantryPilot/.claude/skills/pantrypilot-dev/scripts")
from browser import pantry_browser

with pantry_browser(items=60) as (client, tab):   # client is a Flask test client
    tab.size(390)                                 # phone; tab.size(1300) for desktop
    tab.go("/inventory")
    tab.js("document.querySelector('[data-edit-item]').click()")
    print(tab.wait("document.querySelector('#edit-item-modal').classList.contains('open')"))
    tab.screenshot("/path/to/scratchpad/inventory.png")
```

Look at the screenshots yourself. Dark mode follows the computer's setting, so call `tab.scheme("light")` and `tab.scheme("dark")` to check both.

After changing item rows, modals or `app.js`, confirm that editing and deleting still keep the scroll position, and that search and letter filters still work.

**PDFs:** render with `pdftoppm -r 75 -png file.pdf out` and look at the pages. Try font sizes 8, 12 and 32, long names, and enough items for several pages. If a change to `services/pdf.py` should not affect one of the PDFs, prove it: load the old file with `git show temp-main:services/pdf.py` and compare the bytes.

## Reporting back

Say what changed for the user in plain words, what was tested, and anything that was not. If templates, CSS or JavaScript changed, remind the user to hard-refresh the page.
