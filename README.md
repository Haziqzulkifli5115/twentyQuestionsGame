# Twenty Questions

Twenty Questions is a guessing game set in a dark-fantasy arena. The Oracle secretly picks one of ten things (an animal, a food, an object or a place) and tells you only its category. You have 20 moves to unmask it: ask yes/no questions, make guesses, and once you are halfway through, use the Oracle's Eye for a single hint. The Oracle is powered by an OpenAI model, but the rules are enforced by the game itself: it picks the secret, judges every guess and counts every move, so the model can only answer yes, no, sometimes or unclear. Wins earn points, points earn tiers, and every player has a permanent Game ID on the leaderboard.

**Developers:** see [DEVELOPING.md](DEVELOPING.md). **How it works inside:** see [ARCHITECTURE.md](ARCHITECTURE.md).

## Install and play

1. **Download** the installer for your system from the [Releases page](https://github.com/Haziqzulkifli5115/twentyQuestionsGame/releases/latest):
   - Windows 10 or 11 (64-bit): `TwentyQuestions-Setup-<version>.exe`
   - Linux (64-bit, Ubuntu 22.04+ or Debian 12+): `TwentyQuestions-<version>.AppImage`, or `twenty-questions_<version>_amd64.deb`
2. **Run it** and follow the screens.
   - **Windows:** double-click the file, then Next and Finish. The installer is not code-signed, so Windows may show **"Windows protected your PC"**. Click **More info**, then **Run anyway**.
   - **Linux AppImage:** right-click the file, open **Properties → Permissions**, tick **Allow executing file as program**, then double-click it. (Terminal: `chmod +x TwentyQuestions-*.AppImage`.)
   - **Linux .deb:** double-click the file and press **Install**.
3. **Open the game** from the Start menu or desktop icon (Windows), or from your applications menu (Linux). A small Twenty Questions window opens, and your browser opens the game. **Closing that small window stops the game.**
4. **First time only:** paste your OpenAI API key, press **Test key**, then **Save and play**. Add an email address and app password only if you want **Forgot password** to work; otherwise press **Skip email**.

   ![The first-run pop-up](docs/setup-popup.png)

5. **Create an account and play.**

Nothing else to install: no Python, Node.js, Docker or database. Everything is inside the installer.

## The rules

- The Oracle picks one secret: elephant, penguin, pizza, banana, bicycle, guitar, umbrella, pyramid, moon or telescope. You are told its category.
- Every move uses one of your **20 questions**: a question, a wrong guess and the hint all cost one.
- The Oracle answers a question with exactly one word: **yes**, **no**, **sometimes** or **unclear**.
- A right guess wins at once. "an elephant", "the bike" and plurals count.
- The **hint** unlocks after 10 questions and can be used once. It never says the secret's name.
- You lose when the 20th question is used without a right guess. The Oracle then reveals the secret.
- Questions and guesses are 2 to 200 characters.
- **Scoring:** a win is worth 21 minus the questions used (a first-try win scores 20). Points decide your tier: Squire, Warden, Vanguard, Champion, Warlord, Mythic.

## Controls

| Key or button | Does |
| --- | --- |
| Type in the box, then **Enter** or **Ask** | Ask a yes/no question |
| **Shift+Enter** or **Guess** | Guess the secret |
| **Hint** button | Use the Oracle's Eye (after 10 questions, once per game) |
| **F11** | Full screen (browser) |
| **Settings** (top right) | Change your OpenAI key, model or email |

## Your OpenAI key and what it costs

The key is **your own**, and OpenAI charges **your** account for every question. One full game costs about **$_AVERAGE_COST_PER_GAME_** on average (from the [cost report](submission/cost_report.md)). Set a monthly spending limit at platform.openai.com if you want a cap.

The key is stored only on your computer, in your data folder (below). The game never shows it again in full: Settings shows only its last four characters.

## Where your data lives

| System | Folder |
| --- | --- |
| Windows | `%APPDATA%\TwentyQuestions\` |
| Linux | `~/.config/twenty-questions/` |

It holds `settings.json` (your key and email settings, readable only by you), `twenty.db` (accounts, Game IDs, saved games and the leaderboard) and `game.log`. Updating the game keeps this folder.

## Uninstall

- **Windows:** Settings → Apps → Twenty Questions → Uninstall. It asks **"Also remove my data?"** (default: No).
- **Linux AppImage:** delete the file. To remove your data too: delete `~/.config/twenty-questions`.
- **Linux .deb:** `sudo apt remove twenty-questions`, then delete `~/.config/twenty-questions` if you want your data gone.

## Troubleshooting

| Problem | Try this |
| --- | --- |
| The page does not open | Click **Open the game** in the small Twenty Questions window. If the window is gone, start the game again from the menu. |
| "Key rejected" or "no credit left" | The pop-up opens again. Paste a working key and press **Test key**. Check your credit at platform.openai.com. |
| Port in use | Nothing to do: the game picks a free port by itself. Use the address shown in the small window. |
| I want to change my key | Press **Settings** (top right), paste the new key, **Test key**, **Save and play**. |
| Forgot password does nothing | Password reset needs an email. Add one in **Settings** with an app password, then press **Test email**. |
| Windows protected your PC | Click **More info**, then **Run anyway**. |
| The AppImage does not start | Make it executable (step 2). On older systems install FUSE: `sudo apt install libfuse2`. Or use the `.deb`. |
