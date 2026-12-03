@echo off
title GridWatch - Simulation Launcher
color 0A

echo ========================================================
echo           GRIDWATCH: SINGLE-LAPTOP SIMULATION
echo ========================================================
echo.
echo Configuring local environment...
python scripts/setup_simulation.py

echo.
echo Starting Nodes A, B, and C...
start "GridWatch Node A" cmd /k "python run_node.py A"
start "GridWatch Node B" cmd /k "python run_node.py B"
start "GridWatch Node C" cmd /k "python run_node.py C"

echo.
timeout /t 3 /nobreak >nul
echo Opening Dashboard...
start http://127.0.0.1:8101
pause