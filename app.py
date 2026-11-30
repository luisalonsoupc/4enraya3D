from flask import Flask, render_template, request
from flask_cors import CORS
from flask_socketio import SocketIO, emit, join_room, leave_room
import os
from game_logic import Game, GameState
import uuid

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret-key')
CORS(app)
socketio = SocketIO(app, 
    cors_allowed_origins="*",
    ping_timeout=60,
    ping_interval=10,
    transports=['polling', 'websocket'],
    logger=False,
    engineio_logger=False,
    manage_session=False
)

games = {}
players = {}


class PlayerSession:
    def __init__(self, player_id, name):
        self.player_id = player_id
        self.name = name
        self.game_id = None
        self.color = None


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/health')
def health():
    return {'status': 'ok'}, 200


@socketio.on('connect')
def handle_connect():
    player_id = str(uuid.uuid4())
    players[request.sid] = PlayerSession(player_id, f"Player_{player_id[:8]}")
    emit('connected', {'player_id': player_id, 'sid': request.sid})
    print(f"Player connected: {request.sid}")


@socketio.on('disconnect')
def handle_disconnect():
    sid = request.sid
    if sid in players:
        player = players[sid]
        if player.game_id and player.game_id in games:
            game = games[player.game_id]
            game.set_disconnected(player.player_id)
            socketio.emit('opponent_disconnected', {'message': 'Opponent disconnected'}, 
                         room=player.game_id)
        del players[sid]
    print(f"Player disconnected: {sid}")


@socketio.on('create_game')
def handle_create_game(data=None):
    sid = request.sid
    print(f"[DEBUG] create_game handler called, sid={sid}, data={data}")
    
    if sid not in players:
        print(f"[DEBUG] sid not in players, returning")
        return
    
    game_id = str(uuid.uuid4())[:12]
    game = Game(game_id)
    games[game_id] = game
    
    player = players[sid]
    player.game_id = game_id
    player.color = 'red'
    game.add_player(player.player_id, player.color)
    
    join_room(game_id)
    print(f"[DEBUG] About to emit game_created for game_id={game_id}")
    emit('game_created', {'game_id': game_id, 'color': 'red', 'status': 'waiting'})
    print(f"Game created: {game_id}")


@socketio.on('join_game')
def handle_join_game(data):
    sid = request.sid
    game_id = data.get('game_id')
    
    if sid not in players or game_id not in games:
        emit('error', {'message': 'Invalid game ID'})
        return
    
    game = games[game_id]
    if game.is_full():
        emit('error', {'message': 'Game is full'})
        return
    
    player = players[sid]
    player.game_id = game_id
    player.color = 'black'
    
    join_room(game_id)
    game.add_player(player.player_id, player.color)
    
    emit('game_joined', {'game_id': game_id, 'color': 'black'})
    socketio.emit('game_started', {
        'board': game.get_board(),
        'current_player': game.get_current_player(),
        'red_tokens': game.get_tokens_remaining('red'),
        'black_tokens': game.get_tokens_remaining('black')
    }, room=game_id)
    
    print(f"Player joined game: {game_id}")


@socketio.on('drop_token')
def handle_drop_token(data):
    sid = request.sid
    stick_index = data.get('stick_index')
    
    if sid not in players:
        return
    
    player = players[sid]
    if not player.game_id or player.game_id not in games:
        emit('error', {'message': 'Not in a game'})
        return
    
    game = games[player.game_id]
    
    if not game.is_valid_move(stick_index, player.color):
        emit('error', {'message': 'Invalid move'})
        return
    
    game.drop_token(stick_index, player.color)
    
    winner = game.check_winner()
    state = {
        'board': game.get_board(),
        'current_player': game.get_current_player(),
        'red_tokens': game.get_tokens_remaining('red'),
        'black_tokens': game.get_tokens_remaining('black'),
        'last_move': stick_index,
        'winner': winner
    }
    
    socketio.emit('board_updated', state, room=player.game_id)
    
    if winner:
        socketio.emit('game_over', {'winner': winner}, room=player.game_id)
    elif game.is_board_full():
        socketio.emit('game_over', {'winner': 'draw'}, room=player.game_id)


@socketio.on('reset_game')
def handle_reset_game():
    sid = request.sid
    if sid not in players:
        return
    
    player = players[sid]
    if player.game_id and player.game_id in games:
        game = games[player.game_id]
        game.reset()
        socketio.emit('game_started', {
            'board': game.get_board(),
            'current_player': game.get_current_player(),
            'red_tokens': game.get_tokens_remaining('red'),
            'black_tokens': game.get_tokens_remaining('black')
        }, room=player.game_id)


if __name__ == '__main__':
    port = int(os.getenv('PORT', 5000))
    socketio.run(app, host='0.0.0.0', port=port, debug=False)
