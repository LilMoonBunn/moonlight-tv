#!/bin/bash
# Keep audio on whichever HDMI port currently has the display attached.
# The port number can change between boots.
export LC_ALL=C
card=$(pactl list short cards 2>/dev/null | awk '{print $2}' | grep -m1 '^alsa_card.pci')
sinkbase=${card/alsa_card/alsa_output}
while true; do
  n=$(pactl list cards 2>/dev/null | grep -E '^\s*hdmi-output-[0-9]+:' | grep -v 'not available' | head -1 | sed -E 's/.*hdmi-output-([0-9]+):.*/\1/')
  if [ -n "$n" ]; then
    if [ "$n" = 0 ]; then p=hdmi-stereo; else p=hdmi-stereo-extra$n; fi
    sink=$sinkbase.$p
    if [ "$(pactl get-default-sink 2>/dev/null)" != "$sink" ]; then
      pactl set-card-profile $card output:$p && sleep 1
      pactl set-default-sink $sink
      pactl set-sink-mute $sink 0
      pactl list short sink-inputs | cut -f1 | while read -r i; do pactl move-sink-input "$i" $sink; done
    fi
  fi
  sleep 10
done
