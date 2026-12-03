@echo off
title GridWatch - IoT Device Simulator
color 0E
echo ========================================================
echo               STARTING IOT DEVICE SIMULATOR
echo ========================================================
echo.
echo Simulating smart meters across the grid...
echo (Press Ctrl+C in this window to stop the simulator)
echo.
python scripts/device_simulator.py
pause