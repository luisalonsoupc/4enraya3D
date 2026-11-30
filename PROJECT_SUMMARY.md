# Project summary

- `app.py`: Python Panel interface, Plotly 3D board and WebSocket server.
- `game_service.py`: in-memory games, player sessions and game actions.
- `game_logic.py`: board, moves and winning-line rules.
- `tests/`: Python game-flow tests.

Panel and Plotly supply the browser-side libraries; game code is written in
Python. One server process and one instance are required because rooms live in
memory. See [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) for deployment settings.
