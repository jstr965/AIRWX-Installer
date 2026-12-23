# AIRWX for Windows

Puts a receive-only airband and weather radio firmware on a Baofeng UV-5R Mini, and edits its channels and zones.

## Download

**[Download AIRWX-Setup-1.1.0.exe](https://github.com/jstr965/AIRWX-Installer/raw/main/AIRWX-Setup-1.1.0.exe)**

If the browser blocks it: [the same installer as a zip](https://github.com/jstr965/AIRWX-Installer/raw/main/AIRWX-Setup-1.1.0.zip).

You must be signed in to GitHub, because this repository is private.

It needs 64-bit Windows 10 or 11. It is not signed, so Windows warns about it: "More info", then "Run anyway".

SHA-256 of the exe: `1fa3eb8327d7d046666ae34a6a8c5ed9c0ff6035f310ddca1ea804bebbe68bb4`

## Read this first

**Nobody has tried this firmware on a real radio yet.** Flashing can leave a radio that does not start, and the only way back may be to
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
