#!/bin/bash

# Define the project directory
WORK_DIR="/home/cam/website"

# --- SET ENVIRONMENT FOR GIT/SSH ---
# This explicitly tells Git where to find the SSH executable.
export GIT_SSH_COMMAND="/usr/bin/ssh"

# --- 1. Pull the latest code from GitHub using the SSH Key ---
echo "Starting git pull..."
cd $WORK_DIR

# We use the full path to the git executable
/usr/bin/git pull origin main

# Check if the pull succeeded before continuing
if [ $? -ne 0 ]; then
    echo "ERROR: Git pull failed. Deployment stopped."
    exit 1
fi
echo "Git pull successful."

# --- 2. Re-install Python dependencies (optional) ---
source venv/bin/activate
/home/cam/website/venv/bin/pip install -r requirements.txt

# --- 3. Restart the web service (gunicorn) ---
# Using absolute paths for sudo and systemctl
echo "Restarting web service..."
/usr/bin/sudo /usr/bin/systemctl restart website

echo "Deployment finished."