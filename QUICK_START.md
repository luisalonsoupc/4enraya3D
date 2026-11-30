# 4enraya3D - Quick Start Guide

## 🎮 What is 4enraya3D?

4enraya3D is a **3D Connect 4 game** where two players compete in real-time on a 3D board. It's like Connect 4 but with:
- A 3D rotating board with 16 sticks
- Ring-like tokens that stack vertically
- Win conditions in all 3D directions
- Beautiful web-based interface playable on mobile and desktop

## 🚀 Quick Start

### Option 1: Run Locally (5 minutes)

```bash
# 1. Navigate to project directory
cd 4enraya3D

# 2. Create and activate virtual environment (Windows)
python -m venv venv
.\venv\Scripts\activate

# Or on macOS/Linux:
python3 -m venv venv
source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run the app
python app.py

# 5. Open browser to http://localhost:5000
```

### Option 2: Deploy to Render (10 minutes)

1. **Create a Render Account**
   - Go to https://render.com
   - Sign up with GitHub

2. **Connect Your Repository**
   - Create new Web Service
   - Connect your GitHub repo containing this project

3. **Configure the Service**
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn --worker-class eventlet -w 1 app:app`
   - **Environment Variables**:
     - `PYTHONUNBUFFERED=true`
     - `SECRET_KEY=your-random-secret-key`

4. **Deploy!**
   - Click "Deploy"
   - Wait 2-3 minutes
   - Share the URL with your friend

### Option 3: Use Docker

```bash
# Build and run with Docker Compose
docker-compose up

# App will be available at http://localhost:5000
```

## 🎯 How to Play

### Setup
1. **Player 1** clicks "Create Game" → Copy the Game ID
2. **Player 2** clicks "Join Game" → Paste the Game ID
3. Game starts automatically when both players are connected

### Gameplay
- **Red** (Player 1) starts first
- Click on any stick to drop your token
- Tokens stack from bottom to top
- Take turns until someone wins

### Controls
| Action | Control |
|--------|---------|
| **Rotate Board** | Click & drag mouse |
| **Zoom** | Scroll mouse wheel |
| **Select Stick** | Click on a stick |
| **Mobile** | Touch and drag to rotate |

## 🏆 Winning Conditions

Get 4 of your tokens in a line:

- **Horizontal**: Same row, same level (height)
- **Vertical**: Same position, different heights (in one stick)
- **Diagonal**: Any diagonal direction (even diagonals in 3D space!)

Each player has **32 tokens** to play.

## 🎨 Game Features

✅ **Beautiful 3D Board** - Rendered with Three.js  
✅ **Real-time Multiplayer** - WebSocket communication  
✅ **Responsive Design** - Works on mobile and desktop  
✅ **Game History** - Keep track of moves  
✅ **Easy Game Sharing** - Copy/paste game IDs  
✅ **Instant Updates** - No page refresh needed  

## 📱 Project Structure

```
4enraya3D/
├── app.py              # Flask server + Socket.IO
├── game_logic.py       # Game rules and board logic
├── requirements.txt    # Python dependencies
├── Procfile            # Deployment config
├── Dockerfile          # Docker config
├── docker-compose.yml  # Docker Compose config
├── README.md           # Main documentation
├── templates/
│   └── index.html      # Web interface
└── static/
    └── game.js         # 3D game client (Three.js)
```

## 🔧 Technical Stack

| Component | Technology |
|-----------|-----------|
| **Backend** | Flask + Flask-SocketIO |
| **Frontend** | HTML5 + Three.js |
| **Real-time** | WebSocket (Socket.IO) |
| **Server** | Gunicorn (WSGI) |
| **Deployment** | Render, Heroku, Docker |

## 🐛 Troubleshooting

### "Cannot connect to server"
- Check if Flask app is running: `http://localhost:5000/health`
- Try a different port if 5000 is taken

### "Game ID won't join"
- Make sure the Game ID is copied exactly
- Check that both players' connections are active
- Try creating a new game

### "Board won't rotate"
- Try a different browser
- Check if you have JavaScript enabled
- Try refreshing the page

### Mobile performance issues
- Reduce browser zoom level
- Close other apps to free memory
- Use Chrome/Firefox (most optimized)

## 🌐 Deploy on Different Platforms

### Render.com (Recommended)
- Easiest setup
- Free tier available
- Automatic deployments from GitHub
- [Render Deployment Guide](DEPLOYMENT_GUIDE.md)

### Heroku
- Classic platform-as-a-service
- Uses Procfile automatically
- Free tier discontinued

### AWS/Google Cloud
- More control, more complex
- Higher cost
- Better for production

### Local Network
- Play with friends on same WiFi
- Run on your machine's IP address

## 📝 Configuration

Create a `.env` file in the root directory:

```env
FLASK_ENV=production
SECRET_KEY=your-very-secret-key-here
PORT=5000
DEBUG=False
```

## 🎓 Learning Resources

- **Three.js Documentation**: https://threejs.org/docs/
- **Flask-SocketIO**: https://flask-socketio.readthedocs.io/
- **Game Theory**: Connect 4 strategies and tactics

## 🤝 Contributing

Found a bug? Want to add features?

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📄 License

MIT License - feel free to use this project however you like!

## 🙋 Support

- **Issues**: Create an issue on GitHub
- **Questions**: Check existing issues first
- **Feedback**: We'd love to hear from you!

## 🎉 Enjoy!

4enraya3D is designed for fun competitive play. Challenge your friends, master the 3D strategies, and become the champion! 

**Have fun! 🚀**
