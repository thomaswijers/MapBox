@echo off
rem Copies the app to the Pi, installs what it needs and restarts it. Run it from anywhere:
rem   C:\Users\loran\Desktop\Projects\MapBox\deploy\deploy.bat
rem It asks for the Pi's password twice (copy, then setup and restart).

cd /d "%~dp0.."
rem Build static/style/index.css from static/style/*.scss, so the Pi never gets old styles.
call npm run css --silent || exit /b 1
scp -r app.py backup.py config.py drawing.py effects.py images.py library.py notes.py overlays.py screen.py security.py sessions.py slate_screens.py storage.py ^
  templates static deploy dnd@dndMapBox.local:/opt/mapbox/ || exit /b 1
ssh -t dnd@dndMapBox.local "sed -i 's/\r$//' /opt/mapbox/deploy/*.sh && sudo bash /opt/mapbox/deploy/pi-setup.sh && rm -f /opt/mapbox/groups.py /opt/mapbox/static/js/groups.js /opt/mapbox/static/js/session.js /opt/mapbox/static/images/icons/make_icons.py /opt/mapbox/static/images/icons/arrow-left.svg /opt/mapbox/static/images/icons/arrow-right.svg /opt/mapbox/static/images/icons/loading.svg && sudo systemctl restart mapbox && echo Sheikah Map Tool restarted."
