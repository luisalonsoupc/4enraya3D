# 4enraya3D

Two players play Connect 4 on a 4 x 4 x 4 board. Create a game, share its ID,
and join from a second browser. Red plays first; four tokens in a line wins.

The application and game rules are written in Python. Panel and Plotly provide
the browser interface and 3D board, and Panel uses a WebSocket for live updates.
Their browser libraries contain JavaScript; this repository has no handwritten
JavaScript or Node.js runtime.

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
**Create Game**; the second can click its code in **Open games** or enter the
ID and select **Join Game**. Scroll to zoom, and drag anywhere over the board
view to rotate, including its extended front edge. The cursor shows your ring;
hover a stick to highlight it and click it to drop the ring. Select
**Play Again** after a game ends.

## Deploy and test

See [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) for Render configuration and
[RULES_AND_STRATEGY.md](RULES_AND_STRATEGY.md) for the rules. Run the Python
tests with:

```bash
python -m unittest discover -s tests -v
```

Games and player sessions are stored in memory. Use one server process and
one Render instance; restarting or redeploying ends existing games.
