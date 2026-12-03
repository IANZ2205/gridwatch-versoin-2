@echo off
title GridWatch - LAN Setup & Launch
color 0B

echo ========================================================
echo           GRIDWATCH: PHYSICAL LAN DEPLOYMENT
echo ========================================================
echo.
echo Please configure this laptop for the local network.
python setup_node.py

echo.
echo Starting this node...
set /p NODE_ID="Which node did you just configure? (Type A, B, or C): "
echo.
python run_node.py %NODE_ID%
pause