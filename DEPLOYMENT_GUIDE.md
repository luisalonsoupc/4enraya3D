# Deploy 4enraya3D on Render

Connect the repository to a Render Python web service and configure:

| Setting | Value |
| --- | --- |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `python app.py` |
| Instances | 1 |

For an existing service, change the Start Command in **Settings**; Render does
not automatically replace the command configured there when the Procfile
changes. The application reads Render's `PORT` and `RENDER_EXTERNAL_HOSTNAME`
environment variables for its server and WebSocket origin.

The repository's `.python-version` specifies Python 3.11.11. A `PYTHON_VERSION`
environment variable in Render takes precedence; set it to `3.11.11` or
remove it to use the file. `PYTHONUNBUFFERED=true` is optional.

Games and player sessions are stored in memory. Keep one server process and one
instance: separate instances do not share games. In Render, check **Compute >
Manual Scaling**; the free plan is limited to one instance.

After deploying, open the URL in two browser windows. Create a game in one,
join with its ID in the other, and play a move. A restart or deployment ends
active games. If the interface does not connect, check the Render logs and
ensure the browser and any proxy allow WebSocket connections.

If upgrading from a deployment with a 500 error, redeploy with the build
command above so Render installs the dependency constraints in `requirements.txt`.
