# 4enraya3D

Two players play Connect 4 on a 4 x 4 x 4 board. Create a game, share its ID,
and join from a second browser. Red plays first against blue; four tokens in a
line wins.

The application and game rules are written in Python. Panel and Plotly provide
the browser interface and 3D board, with a small browser-side script for
interaction and animation. Panel uses a WebSocket for live updates; no Node.js
runtime is required.

## Run locally

Use Python 3.10 or later (Render is configured for Python 3.11.11):

```bash
python -m venv venv
```

Activate the virtual environment (`.\venv\Scripts\activate` on Windows or
`source venv/bin/activate` on macOS/Linux), then run:

```bash
pip install -r requirements.txt
python app.py
```

Open http://localhost:5000 in two browser windows. The first player selects
**Create Game**; the second selects its code under **Join a game**. The board appears
once the opponent has joined. The colored
cards show your color and whose turn it is; each small rectangle represents a
remaining ring, arranged to suit the screen orientation. Scroll to zoom, and
drag anywhere in the square board view, including its black margin, to rotate.
With a mouse, hover a stick and click it to drop the ring shown by the cursor.
On a touchscreen, tap a
stick to highlight it, then tap the same stick again to drop a ring; tap a
different stick to select that one instead. When someone wins,
the winning rings pulse brightly from their own color toward white on both boards. Select **Revancha**
after a game ends to play again; the player who did not start the last game moves first.
Select **Salir** at any time to return to the first screen; this ends the game for both players.
Each player can rotate their own view at any time, including during the other
player's turn and while a ring is falling. A falling ring pauses while you
drag and resumes when you release the mouse. The clicked ring starts falling
immediately and your board dims; if the move is rejected, the preview is removed. When moves arrive
quickly, each view catches up to the latest board rather than replaying an
outdated animation queue.

## Deploy and test

See [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) for Render configuration and
[RULES_AND_STRATEGY.md](RULES_AND_STRATEGY.md) for the rules. Run the Python
tests with:

```bash
python -m unittest discover -s tests -v
```

Node.js is needed for the browser interaction regression test; without it,
that test is skipped.

Games and player sessions are stored in memory. Use one server process and
one Render instance; restarting or redeploying ends existing games.
