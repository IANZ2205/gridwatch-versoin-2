@echo off
title GridWatch - Physical Server Node
color 0A

echo ========================================================
echo               GRIDWATCH SERVER LAUNCHER
echo ========================================================
echo.
echo This computer will act as ONE node in the distributed cluster.
set /p NODE_ID="Which node is this computer? (Type A, B, or C): "

echo.
echo Starting Node %NODE_ID%...
echo (Leave this window open. To stop the server, press Ctrl+C)
echo.

python run_node.py %NODE_ID%

pause