#!/bin/bash

echo "🔧 Fixing Docker permissions..."

# Add current user to docker group
sudo usermod -aG docker $USER

echo "✅ User $USER added to docker group"
echo "⚠️  You need to log out and log back in (or restart) for changes to take effect"
echo ""
echo "Alternative: Run with sudo for immediate fix:"
echo "  sudo python worker.py <master_ip>"
echo "  sudo python master.py"