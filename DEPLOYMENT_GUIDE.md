# Deploy 4enraya3D on Render.com

This guide will help you deploy 4enraya3D to Render.com so you can play with friends worldwide!

## Prerequisites

- GitHub account with this repository
- Render.com account (free signup)
- 5-10 minutes of setup time

## Step-by-Step Deployment

### 1. Push Code to GitHub

First, make sure your code is on GitHub:

```bash
# Initialize git (if not already done)
git init
git add .
git commit -m "Initial commit: 4enraya3D game"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/4enraya3D.git
git push -u origin main
```

### 2. Create Render Account

1. Go to https://render.com
2. Click "Sign up"
3. Sign in with GitHub (recommended)
4. Authorize Render to access your repositories

### 3. Create a Web Service

1. Click **"New +"** button
2. Select **"Web Service"**
3. Find your `4enraya3D` repository
4. Click **"Connect"**

### 4. Configure the Service

Fill in the configuration form:

| Field | Value |
|-------|-------|
| **Name** | `4enraya3d` |
| **Environment** | `Python 3` |
| **Region** | Choose closest to you |
| **Branch** | `main` |
| **Build Command** | `pip install -r requirements.txt` |
| **Start Command** | `gunicorn --worker-class eventlet -w 1 app:app` |

### 5. Add Environment Variables

Scroll down to "Environment" section:

1. Click **"Add Environment Variable"**
2. Add these variables:

```
PYTHONUNBUFFERED=true
SECRET_KEY=your-random-secret-key-here
```

**To generate a secure SECRET_KEY**, run this in Python:
```python
import secrets
print(secrets.token_urlsafe(32))
```

### 6. Deploy!

1. Click **"Create Web Service"**
2. Wait for deployment (2-3 minutes)
3. You'll see a URL like `https://4enraya3d.onrender.com`
4. Click the URL to open your game!

## 🎉 You're Live!

Share your game URL with friends:
- Each player goes to the URL in their browser
- One player creates a game and copies the Game ID
- Other player joins with the Game ID
- Play together!

## 📱 Testing

After deployment:

1. Open the game URL on your computer
2. Open in a new incognito window to simulate two players
3. Create a game, join it, and test gameplay
4. Test on mobile devices

## 🔗 Share Your Game

Create a shareable link in your Render dashboard:

1. Go to your service settings
2. Copy the web URL
3. Share with friends via:
   - Messaging apps
   - Social media
   - Email
   - QR code

## Troubleshooting

### "Build failed"
- Check that `requirements.txt` exists
- Verify file permissions
- Look at build logs in Render dashboard

### "Application failed to start"
- Check "Runtime logs" in Render dashboard
- Ensure `app.py` exists and is correct
- Verify all imports in app.py are correct

### "Can't connect to game server"
- Check if service is running (should say "Live" in Render)
- Verify the Render start command is `gunicorn --worker-class eventlet -w 1 app:app`
- Refresh the page
- Try a different browser
- Check browser console for errors (F12)

### "Game runs slowly"
- This is normal with free tier
- Render starts services as needed (may take 10-30 seconds first visit)
- Upgrade to paid plan for consistent performance

## 💰 Pricing

- **Free Tier**: Perfect for testing
  - Spins down after 15 minutes of inactivity
  - Games restart slowly
  - Good enough for casual play

- **Paid Plan**: $7/month
  - Always running
  - Better performance
  - Better for frequent players

## 📊 Monitoring

In your Render dashboard:

- **Metrics**: View CPU, memory, network usage
- **Logs**: See real-time server logs
- **Events**: Track deployments and status

## 🔄 Auto-Deploy

Render automatically redeploys when you:
1. Push changes to your GitHub `main` branch
2. Modify environment variables
3. Update service settings

No manual deployment needed!

## Security Tips

1. **Keep SECRET_KEY secret** - Don't commit it to GitHub
2. **Use strong passwords** - On your Render account
3. **Monitor logs** - Watch for unusual activity
4. **Update dependencies** - Keep Flask, SocketIO updated

## Need Help?

- **Render Support**: https://render.com/support
- **GitHub Issues**: Create an issue in your repository
- **Community**: Check Render community forums

## Next Steps

After deploying:

1. ✅ Test gameplay thoroughly
2. ✅ Optimize performance if needed
3. ✅ Share with friends and family
4. ✅ Collect feedback for improvements
5. ✅ Consider adding features (leaderboard, chat, etc.)

## Deployment Checklist

- [ ] Code pushed to GitHub
- [ ] Render account created
- [ ] Web Service connected to repo
- [ ] Environment variables set
- [ ] Build command correct
- [ ] Start command correct
- [ ] Service deployed and running
- [ ] Game URL accessible
- [ ] Tested on desktop
- [ ] Tested on mobile
- [ ] Shared with friends
- [ ] Enjoying the game! 🎉

## Alternative Deployment Options

### Railway.app
Similar to Render, slightly different interface

### Fly.io
Distributed deployment, more performance

### AWS/Google Cloud
More control, more complex setup

For this guide, we recommend **Render** - it's the easiest!

---

**Happy gaming! 🎮**

Questions? Check the main README.md or QUICK_START.md
