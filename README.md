# ATGMaster Controller

Desktop preset editor, librarian, and backup tool for the **Peavey AT-200** / **Antares ATG** guitar system.

> Independent open-source project for interoperability and preservation. Not affiliated with or endorsed by Peavey or Antares.

---

## Download (No Python Required)

Go to the **[Releases](../../releases)** page and download the `.zip` for your operating system:

- **Windows:** `ATGMaster-Windows-x64.zip` → extract and run `ATGMaster.exe`
- **Linux:** `ATGMaster-Linux-x64.zip` → extract, run `chmod +x ATGMaster` if needed, and launch `./ATGMaster`
- **macOS (Apple Silicon):** `ATGMaster-macOS-arm64.zip` → extract and run `ATGMaster.app` from inside the `ATGMaster-macOS` folder

### First-Launch Notes (Unsigned Builds)
- **Windows:** If SmartScreen warns *"Windows protected your PC"*, click **More info → Run anyway**.
- **macOS:** Since the app is not notarized with an Apple Developer ID, run `xattr -cr ATGMaster.app` in Terminal once (or Right-click → Open) and keep `ATGMaster.app` inside its extracted folder so `data/` and `backups/` remain accessible.
- **Linux (Arduino StrapBox only):** Your user may need serial port permissions: `sudo usermod -a -G dialout $USER` (Ubuntu/Debian/Fedora) or `sudo usermod -a -G uucp $USER` (Arch/Manjaro). Then, log out and back in.

---

## Features

   # Preset Editing & Live Control
   - **13 Guitar & Pickup Models:** Electric 2-pickup, electric 3-pickup, bass, and 3 acoustic models with interactive pickup switching.
   - **Performance Controls:** Virtual Capo (`-12` to `+12` semitones), Solid-Tune toggle, Noise Gate threshold (`Off`, `-93 dB` to `-30 dB`), and FX Pedal Pitch Shift travel modes (`0 → +12`, `0 → -12`, `-12 → +12`, `-100 → +100 cents`).
   - **Stock & Custom Tuning:** 12 built-in tunings (*Drop D*, *DADGAD*, *Open G/D/E/A*, etc.) plus per-string custom tuning in semitones or **Fine mode (cents, `-2400` to `+2400`)** with live resulting note names.
   - **Stock & Custom Doubling:** 9 built-in doublings (*Octave Up/Down*, *7-String*, *12-String*, etc.) plus per-string custom doubling in semitones or cents.
   - **Live Audition:** Test custom tuning/doubling settings directly on the guitar (*Send Custom Parameters*) without overwriting your saved PC library.

   # Global Guitar Parameters
   - **Global Transpose** (`Standard`, `-1 Eb` to `-5 B`, `-12 Bass`, `+12 Oct`), **Master Volume / Boost** (`-12 dB` to `+12 dB`), **Tuning Reference** (`433 Hz`–`452 Hz`), and **Master Detune** (`-63` to `+64 cents`).
   - **String Gain Calibration (Piezo):** Individual `-6 dB` to `+6 dB` gain trim per string (Strings 6 to 1).

   # 64-Slot Librarian & Hardware Sync
   - **Full 64-Slot Management:** Browse, rename, reorder (drag & drop), clear, add patch notes, and save presets to any slot (`00`–`63`).
   - **Visual Sync Status:** Automatically compares your local library with the guitar on startup (**Green** = synced with guitar, **Blue** = differs from guitar, with a prompt to load either version).
   - **Backup & Restore:**
   - **Backup Guitar:** Read all 64 presets directly from the AT-200 into a timestamped JSON file.
   - **Flash Backup to Guitar:** Write any saved 64-preset backup JSON straight back to the guitar's flash memory.
   - **Backup / Restore Library:** Export and restore your local presets and groups in JSON format.
   - **Upload to Hardware:** Bulk-write all 64 local presets to the guitar.

   # Flexible Operation & Customization
   - **4 Connection Modes:** Bidirectional MIDI, 1-way *Send Only* MIDI, Arduino StrapBox, and offline **Standalone Mode**.
   - **Manual MIDI Port Selector:** Switch MIDI Output/Input ports or re-detect hardware from **Global Parameters → Hardware Connection & Options**.
   - **StrapBox Integration (Optional):** Automatically detects an Arduino StrapBox over USB and unlocks the **Performance Groups** panel (10 groups × 4 directional shortcuts + Default Patch) with EEPROM sync.
   - **Custom Model Names & Icons:** Edit `data/models.json` and drop custom `.png` files into `data/icons/`.


## Connecting Your Guitar

1. **Bidirectional USB-MIDI Interface (MIDI IN and MIDI OUT via Y cable):**  
   Power on the AT-200 and launch the app. It automatically detects the guitar, reads all 64 slots, and highlights slots in **Green** (synced with guitar) or **Blue** (differs from local library).
2. **1-Way MIDI Cable (Standard MIDI cable connected to interface MIDI OUT. Send Only):**  
   If your cable only transmits MIDI to the guitar, choose **MIDI Controller (Send Only)** at startup. You can edit, audition, and flash presets, while *Backup Guitar* (read) is disabled.
3. **Arduino StrapBox (ATmega328P — Uno / Nano / Pro Mini):**  
   Detected automatically over USB, unlocking the Performance Groups panel.
4. **Standalone Mode:**  
   Works offline to organize and edit presets locally in `data/patches.json`.

You can also change MIDI ports manually at any time under **Global Parameters → Hardware Connection & Options**.

---

## Customizing Guitar Model Names & Icons

Inside the `data/` folder next to the executable:
- Edit `data/models.json` in any text editor to customize model tooltip names.
- Place custom `.png` images in `data/icons/` matching the `"icon"` keys in `data/models.json`.

---

## Technical Documentation & Source

- **SysEx Protocol Specification (Developers):** see [`docs/SYSEX_PROTOCOL.md`](docs/SYSEX_PROTOCOL.md)
- **Running from source:** `pip install -r requirements.txt && python main.py`

## License
MIT License.