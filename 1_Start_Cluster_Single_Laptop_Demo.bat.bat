@echo off
title GridWatch - Distributed System Launcher
color 0B

echo ========================================================
echo               GRIDWATCH DISTRIBUTED SYSTEM
echo ========================================================
echo.
echo [1/3] Starting Node A...
start "GridWatch Node A" cmd /k "python run_node.py A"

echo [2/3] Starting Node B...
start "GridWatch Node B" cmd /k "python run_node.py B"

echo [3/3] Starting Node C...
start "GridWatch Node C" cmd /k "python run_node.py C"

echo.
echo Waiting for nodes to boot up...
timeout /t 3 /nobreak >nul

echo Opening the Dashboard in your default browser...
start http://127.0.0.1:8101

echo.
echo ========================================================
echo GridWatch is now running!
echo To stop the system, simply close the three terminal windows.
echo You can close this launcher window.
echo ========================================================
pause