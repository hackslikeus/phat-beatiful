#!/bin/bash 
bash
mkdir phatbeat
mkdir phatbeat/extras
cd phatbeat
git clone https://github.com/hackslikeus/phat-beatiful.git
mv index.html /var/www/index.html
mv demo_iframe.html /var/www/demo_iframe.html
mv phatbeat/extras/rpimonitor/data.conf /etc/rpimonitor
mv phatbeat/extras/rpimonitor/*.conf /etc/rpimonitor/template
mv phatbeat/extras/rpimonitor/*.png /usr/share/rpimonitor/web/img/
mv radio.m3u /mnt/dietpi_userdata/Playlists/
cp /etc/asound.conf /etc/oldasound.conf
mv /Configs/asound.conf /etc/asound.conf
mv /Configs/phatbeat_vudotservice /etc/systemd/system/phatbeat_vu.service
mv /Configs/flask_web.service /etc/systemd/system/flask_web.service
mv /Configs/barebuttons.service /etc/systemd/system/barebuttons.service
done
