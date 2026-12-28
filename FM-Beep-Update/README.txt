AIR + WX: FM radio and key-beep update
======================================
Josh Bradac, K3LH. Built 2026-12-23 from the AIR + WX source of that day (commit in source/BASE-COMMIT.txt).
Based on Open UV-5R Mini by MegaTheLEGEND and contributors: https://github.com/MegaTheLEGEND/Open-UV5R-Mini
Installer for the original AIR + WX: https://github.com/jstr965/AIRWX-Installer


WHAT IS NEW
-----------
- FM broadcast radio is back (64-108 MHz, on the radio's own FM receiver, receive only).
  Open it with F (#) then 0, or MENU > SYSTEM > FM RADIO (item 17). EXIT goes back.
- Key beeps and the weather-alert siren are tones again instead of clicks.
  Cause: the FM code also holds the audio (DAC) driver the beeps use. Without it the firmware fell back to the
  radio chip's beep, which only clicked.
- Menu key beeps no longer click: a full menu redraw outlasted the beep's 21 ms sound buffer, so the display
  driver now tops the beep up while it draws.
- Still receive only: transmit, FM transmit and Bluetooth stay off.

Tested: the AIR + WX emulator tests (start, PTT says RECEIVE ONLY, airband scan, weather channels, alert pages,
transmit-register and flash-write checks), F+0 and the menu item open the FM radio, all seven flasher checks,
and an emulated flash that matched the file. Flashed and running on one real radio: NRF, stock V0.27, hardware V1.0.
The two emulator "siren" checks look for the old radio-chip beep, so they now fail on purpose: the siren plays
through the DAC, which the emulator cannot hear.

NOW IN THE INSTALLER: AIRWX-Setup-1.4.0 has this change together with the Settings-tab support. Most people want that,
not this folder. This folder is the record of the change, and the tools for flashing with Python.
There is no weather alert while the FM radio is open. It goes on when you close it.


WHAT IS IN HERE
---------------
firmware/
  airwx-fm-beep2-NRF-V0.27.bin   The firmware alone (firmware.bin), for builders.
  SHA256SUMS.txt
                                 The ready-made .ufw is not here: it holds Baofeng's own loader, which is not ours to
                                 share. Use the installer, or make one from your own stock file (tools/mkufw.py of
                                 Open UV-5R Mini).
source/
  airwx-fm-radio.patch           The change, as a git diff (6 files).
  patched-files/                 The same 6 files in full.
  BASE-COMMIT.txt                The AIR + WX commit the patch applies to.
tools/
  uv5r_flasher.py                The project's Python flasher, with DTR/RTS left ON (two lines). CP2102 cables
                                 only answered with them on. Goes in Open-UV5R-Mini-main\tools\.
  Install-UV5R-Mini-Flasher.bat  Installs Python + pyserial, downloads Open-UV5R-Mini, opens the flasher.
                                 Copy tools\uv5r_flasher.py over the downloaded one after the first run.
  airwx_csv.py                   AIR + WX memory tool (airports near you, check, write, restore).
  airwx_gui.py                   A window for airwx_csv.py. Run: py tools\airwx_gui.py
  AIRWX-Memories.bat             Double-click shortcut for the window.
  uv5rmini-ping-test.ps1         Read-only cable test: pings update mode with DTR/RTS off and on.


FLASHING (Python flasher)
-------------------------
Baofeng's stock file (stock-nrf-v0.27-hw1.7.ufw) is not included; the flasher's README says where to get it.
1. Charge the battery fully. Close CHIRP and anything else using the COM port.
2. Stock .ufw = Baofeng's file. From file = the .ufw you made.
3. Loader speed: 9600. Faster speeds dropped data on a CP2102 cable and stopped the flash part-way.
4. Check image: every row ok. Flash. With the radio off and the cable pushed in, hold PTT-A and = (PTT-B and =
   on hardware V1.0) and switch it on. About 12 minutes.
If it stops part-way: the screen stays dark and the loader waits. Leave the cable in, switch the radio ON with NO
keys held FIRST, then press Flash within 2 seconds. It continues.

Flashing can leave a radio that does not start. Use a radio you can afford to lose.
It may be used and shared, not sold (the licence of Open UV-5R Mini). The firmware contains JieLi's FM and audio
libraries, unmodified, under Apache-2.0 (LICENSE-JieLi.txt).
