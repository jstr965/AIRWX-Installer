# AIRWX for Windows

Puts a receive-only airband and weather radio firmware on a Baofeng UV-5R Mini, and edits its channels, zones, settings and boot screen.

## Download

**[Download AIRWX-Setup-1.3.0.exe](https://github.com/jstr965/AIRWX-Installer/raw/main/AIRWX-Setup-1.3.0.exe)**

If the browser blocks it: [the same installer as a zip](https://github.com/jstr965/AIRWX-Installer/raw/main/AIRWX-Setup-1.3.0.zip).

You must be signed in to GitHub, because this repository is private.

It needs 64-bit Windows 10 or 11. It is not signed, so Windows warns about it: "More info", then "Run anyway".

SHA-256 of the exe: `3d01f23afb009da603a75632f277a05216c16300fce8afcccbd219b50a01e414`

Earlier versions: [1.2.0](https://github.com/jstr965/AIRWX-Installer/raw/main/AIRWX-Setup-1.2.0.zip), [1.1.0](https://github.com/jstr965/AIRWX-Installer/raw/main/AIRWX-Setup-1.1.0.zip).

## New in 1.3.0

A **Boot screen** tab: put a picture of your own in the radio, shown when it is switched on. It works with the firmware of 1.1.0 and
later. The firmware in this version is the same as in 1.2.0.

## New in 1.2.0

A **Settings** tab. Most settings work with the firmware of 1.1.0. Volume, AM fix, brightness, battery, sleep and the button map
are grey until the firmware of 1.2.0 is on the radio. You do not have to update it.

## Read this first

The firmware of 1.1.0 is reported to work on one radio (V1.0, V0.26). **The firmware of 1.2.0 was tested on a computer only.** Flashing can leave a radio that does not start, and the only way back may be to
open its case. Use a radio you can afford to lose.

## Put the firmware on the radio

1. Start **AIRWX Install Firmware** from the Start menu.
2. Say which radio it is. The page tells you where to look. If the answers do not fit each other, it stops.
3. Press **Download and prepare**. This does not touch the radio.
4. Charge the battery fully, switch the radio off, plug in the cable.
5. Press **Install** and choose the cable's port. Then hold PTT-A and `=` (PTT-B and `=` on hardware V1.0) and switch the radio on.
6. Leave it alone for several minutes, until it says it is done.

The same page puts Baofeng's firmware back.

## Credit

Made from [Open UV-5R Mini](https://github.com/MegaTheLEGEND/Open-UV5R-Mini) by MegaTheLEGEND and contributors, with MM9PDY's update
loader. It may be used and shared, not sold: [LICENSE.md](LICENSE.md). The setup also installs the licences of the other parts.
