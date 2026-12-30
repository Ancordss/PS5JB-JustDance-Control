# PS5JUSTD-Reloaded

Play **Just Dance** (2014 to 2022, PS4 versions running on PS5) on a **jailbroken PS5** using **Nintendo Switch Joy-Cons** or **any Smartphone**, without needing Ubisoft servers, PSN, or a PlayStation Camera.

> Branding: **PS5JUSTD-Reloaded**. The built ELF (`PS5JustDance.elf`) and config path (`/data/PS5JustDance/config.ini`) keep their original names for drop-in compatibility.

Built on the same freestanding stub injection architecture as `PS5Instrumentalizer`.

## How It Works

All PS4 editions of Just Dance (`Just Dance 2014` through `Just Dance 2022`) include native, **100% offline** support for up to 4 **PlayStation Move** controllers (`libSceMove.sprx`), scoring dance moves purely from the 3-axis accelerometer and 3-axis gyroscope (no PlayStation Camera required).

`PS5JustDance.elf` runs in the background on the PS5:
1. Automatically detects any Just Dance edition (`CUSA*`) when launched.
2. Injects a freestanding, position-independent stub (`build/stub.bin`) into the game process and hooks both `libSceMove` (`sceMoveInit`, `sceMoveOpen`, `sceMoveGetDeviceInfo`, `sceMoveReadStateLatest`, `sceMoveReadStateRecent`, `sceMoveSetLightSphere`, `sceMoveSetVibration`) and `libScePad` (`scePadReadState`, `scePadRead`) for full in-game UI menu navigation.
3. Emulates up to **4 PlayStation Move controllers** in real time from **3 simultaneous input sources**:
   - **Switch Joy-Con via Python Bridge (`tools/joycon_bridge.py`)**: reads 1 to 4 Joy-Cons (Left or Right) over Bluetooth HID, converts IMU axes to the PS Move coordinate frame, maps the analog stick to D-Pad navigation, and streams 36-byte `JDM1` UDP packets (port `9052`).
   - **Switch Joy-Con or Smartphone via BetterJoy / DSU (Cemuhook)**: natively compatible with the `DSUS`/`DSUC` v1001 protocol (Windows/Linux/Android/iOS).
   - **Smartphone via Built-in Web UI (`https://PS5_IP:8443`, iPhone and Android)**: embedded HTTP + HTTPS server inside the PS5 payload featuring a trilingual (**ES / EN / PT-BR**) mobile controller UI with first-visit onboarding (pick Player 1..4, enable sensors), a phone-remote layout (pill row for L1 / MOVE + T / R1, big face-button pills, a large circular D-pad dial with OK in the centre, and SELECT / START / Dancing Mode pills), live accelerometer/rumble readouts and sensitivity under the controls, a settings sheet and step-by-step instructions.

---

## How to Use on PS5

1. Enable your PS5 jailbreak and **etaHEN**.
2. Send the payload to the console:
   - Copy `PS5JustDance.elf` to `/data/etaHEN/plugins/` and load it via etaHEN Toolbox, **or**
   - Send it directly to the ELF loader:
     ```sh
     nc -q0 PS5_IP 9021 < PS5JustDance.elf
     ```
3. Launch any **Just Dance** title (PS4 version running on PS5). An on-screen notification will confirm: **"PS5JustDance: Joy-Con / Phone Move support active!"**.

---

## Connecting Your Controllers

### Option 1: Nintendo Switch Joy-Con with `joycon_bridge.py` (Windows / Linux / macOS)

1. Pair your Joy-Con(s) to your computer via Bluetooth.
2. Install `hidapi` and run the bridge pointing to your PS5 IP:
   ```sh
   pip install hidapi
   python3 tools/joycon_bridge.py --ps5-ip 192.168.1.100
   ```
3. On the Just Dance controller selection screen, choose **PS Move** and press **ZR** (Right Joy-Con) or **ZL** (Left Joy-Con) to join!

| Joy-Con Button (Right / Left) | Emulated PS Move / Pad Button | Function in Just Dance |
| --- | --- | --- |
| `ZR` / `ZL` | `T` Trigger + `Move` | Join lobby / Confirm PS Move |
| `R` / `L` / `Home` / `Capture` | `Move` Button | Action / Special |
| `Analog Stick` | `D-Pad Up / Down / Left / Right` | Navigate song list & UI menus |
| `A` / `Down` | `Cross (X)` + `Move` | Confirm in menus |
| `B` / `Left` | `Circle (O)` | Back in menus |
| `X` / `Up` | `Triangle` | Toggle option / Sort |
| `Y` / `Right` | `Square` | Favorite / Search |
| `+` / `-` | `START / OPTIONS` | Pause song |

### Option 2: Joy-Con or Smartphone via BetterJoy / DSU (Cemuhook)

- **On PC (BetterJoy / joycond-cemuhook)**: In `/data/PS5JustDance/config.ini` on the PS5, set `dsu_server_ip = YOUR_PC_IP`. The PS5 will automatically subscribe to port `26760` and map up to 4 Joy-Cons.
- **On Smartphone (MotionSource / DSUController)**: Point the app's UDP output to `PS5_IP` on port `9052`.

### Option 3: Smartphone via Built-in Web UI (iPhone and Android)

1. Open `https://PS5_IP:8443` in your phone's browser. The certificate is self-signed, so accept the browser warning once (Safari: *Show Details*, then *visit this website*. Chrome: *Advanced*, then *Proceed*).
2. The first visit walks through two steps: choose **Player 1..4** and tap **ENABLE SENSORS** (on iPhone, Safari asks for motion access: tap **Allow**). After that the controller view opens directly from the saved preferences; a banner on top lets you re-enable sensors any time.
3. On the Just Dance controller selection screen, choose **PS Move**, not the smartphone app option (that one only looks for Ubisoft's Just Dance Controller app). Then hold **HOLD: MOVE + TRIGGER (T)** on the page to join.
4. During a song tap **DANCING MODE** to lock every control button and also the header (settings/help), sensor activation button and sensitivity slider; only the unlock button responds. Tap it again to unlock and keep dancing. Sensitivity and the live X / Y / Z + Rumble meters are below the controls.
5. Tap the gear (**⚙**) for settings: language (**ES / EN / PT-BR**), player, **Calibration → Center** (takes the phone's current pose as the neutral upright position), sound and haptics switches, tutorial replay, and the **Instructions** sheet with the full step-by-step guide.
6. On iPhone/Android use the browser menu **Add to Home Screen** to install **PS5JUSTD-Reloaded** as a standalone app (embedded manifest and icons served at `/manifest.webmanifest`, `/apple-touch-icon.png`, `/icon-192.png`, `/icon-512.png`).

**Why HTTPS**: mobile browsers only expose `DeviceMotionEvent` on secure pages.
- **iPhone (Safari)** has no way around this, so it needs `https://PS5_IP:8443`.
- **Android (Chrome)** works over HTTPS too. The plain `http://PS5_IP:8080` page also works after you open `chrome://flags/#unsafely-treat-insecure-origin-as-secure`, add `http://PS5_IP:8080`, set it to **Enabled**, and relaunch Chrome.

**Low-latency link, sound and haptics**:
- The page streams 60 Hz binary `JDM1` packets over a **WebSocket** at `/ws` (`wss://` on HTTPS), and falls back to the `/api/m` HTTP query if the WebSocket cannot connect. The link dot in the header turns green when the WebSocket is active.
- A synthesized controller sound plays on button/D-pad presses and a join chime plays when the IMU becomes active; the settings sheet toggles sound and haptics separately.
- In-game `sceMoveSetVibration` / sphere LED values are read back from the in-game stub and pushed over the WebSocket as rumble feedback. On **Android Chrome** the page uses `navigator.vibrate`; **iOS Safari has no Vibration API or Taptic Engine access from web pages**, so iPhone gets a low-frequency audio thump plus a card glow matching the game's rumble intensity. Real Taptic feedback on iPhone would require a native app.
- The accelerometer keeps the true 1 G gravity vector for accurate tilt (the sensitivity slider only boosts dynamic acceleration and gyro); the D-pad Left/Right tilt signs match the physical PS Move axes.
- **Calibration → Center** builds an orthonormal sensor frame from the current gravity vector and applies it to both accelerometer and gyro, so a comfortable angled grip reads as neutral 1 G on Y.

---

## Building and Testing

```sh
export PS5_PAYLOAD_SDK=/opt/ps5-payload-sdk   # or automatically uses ../.deps/sdk/ps5-payload-sdk
make        # builds build/stub.bin and PS5JustDance.elf
make test   # runs host unit tests (protocols, freestanding stub, config/SFO parser, HTTP/HTTPS/WebSocket listeners)
make clean
```

The first build also needs `openssl` and `xxd`: it generates a self-signed ECDSA P-256 certificate into `tls/` and embeds it in the ELF. Delete `tls/` to get a new one. TLS comes from the vendored BearSSL 0.6 in `third_party/bearssl` (MIT). The Makefile also embeds the committed PWA icons from `assets/` into `build/icons.h`. `make test` also uses `curl` and `python3` for the network tests (`tests/ws_probe.py` is a stdlib-only raw WebSocket probe; `tests/ui_check.py` checks the embedded UI ids, D-pad mappings, lock rules, calibration hooks and PWA tags).

## License

Licensed under the GNU Lesser General Public License v2.1 (see `LICENSE.txt`).
