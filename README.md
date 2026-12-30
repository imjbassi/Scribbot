# Scribbot

A low-cost, mostly 3D-printed desktop robot arm that draws on a 3 × 3 inch sticky note.

<p align="center"><img src="media/scribbot_star.gif" alt="Scribbot drawing a star on a sticky note" width="340"></p>

- **4 hobby servos:** MG90S base (through a 2:1 printed gear), MG996R shoulder, MG996R elbow, MG90S wrist
- **Electronics:** Arduino Nano + PCA9685 servo driver, 5 V supply
- **Pen:** a standard Sharpie in a gravity holder. It slides up a few millimeters when it touches the paper, so it presses with just its own weight.
- **Everything printable** is in OpenSCAD source plus ready-to-print STLs (PLA, 0.4 mm nozzle, 0.12 mm layers, no supports)
- **Vision:** a webcam on a printed stand looks at a doodle on a second sticky note, and the arm redraws it

## Build stages

Each folder in [`design/`](design) has a `START_HERE.md` with print settings, hardware and step-by-step assembly, plus diagrams.

| # | Stage | Folder | Status |
|---:|---|---|---|
| 1 | Fit coupons: servo bodies, bearing pocket, slider clearance | [`phase-2`](design/phase-2) | Done |
| 2 | Servo mounting-hole templates | [`mounting-templates`](design/mounting-templates) | Done |
| 3 | Servo mount plates + bearing carrier | [`mechanical-fit-v1`](design/mechanical-fit-v1) | Done |
| 4 | Bearing turntable | [`compact-base-stage-1`](design/compact-base-stage-1) | Done |
| 5 | Base servo mount and gear mesh | [`compact-base-stage-2`](design/compact-base-stage-2), [`base-horn-fit`](design/base-horn-fit) | Done |
| 6 | First power-on: wiring + centering | [`base-servo-test`](design/base-servo-test) | Done |
| 7 | Base calibration + repeatability | [`base-calibration`](design/base-calibration) | Done |
| 8 | Shoulder + load test | [`shoulder-horn-fit`](design/shoulder-horn-fit), [`shoulder-stage`](design/shoulder-stage) | Done |
| 9 | Elbow | [`elbow-stage`](design/elbow-stage) | Done |
| 10 | Wrist + pen holder | [`pen-fit`](design/pen-fit), [`wrist-stage`](design/wrist-stage) | Done |
| 11 | Calibration and drawing software | [`calibration`](design/calibration), [`drawing`](design/drawing) | Done: draws squares, circles, stars and text |
| 12 | Camera stand + vision | [`camera-stand`](design/camera-stand), [`vision`](design/vision) | Done: copies a doodle from one note to another |

**What "Done" means here.** These statuses come from the dated build log in
[`design/CURRENT_BUILD_STATUS.md`](design/CURRENT_BUILD_STATUS.md) and record
work on the author's physical build. They are not hardware tests run by this
repository: CI only compiles the Arduino sketches and runs host-side unit tests
for the vision code. In particular, stages 11–12 rest on on-device runs. The
committed media (`media/scribbot_star.gif`, `media/copy_demo.jpg`) and the
build-log entries are the in-repo evidence, and the log notes that the vision
pipeline was first tested on synthetic photos before the later on-device
"VISION WORKS" entry. Drawing quality and copy accuracy have not been
independently measured here.

[`rotating-base-v1`](design/rotating-base-v1) and [`compact-base-review`](design/compact-base-review) are earlier base designs kept for reference. Don't build them.

The running build log is [`design/CURRENT_BUILD_STATUS.md`](design/CURRENT_BUILD_STATUS.md).

## Geometry

![Scribbot CAD model with its pen on the sticky note](design/wrist-stage/after_this_stage.png)

| | |
|---|---|
| Upper arm, forearm | 120 mm each, joint to joint |
| Shoulder axis | 127 mm above the table (measured) |
| Pen | tip 67 mm below the wrist axis (measured), offset 25 mm forward |
| Drawing area | 60 × 60 mm patch on the sticky note, 135-197 mm out from the base |

## Wiring

| Nano | PCA9685 |
|---|---|
| 5V | VCC |
| GND | GND |
| A4 | SDA |
| A5 | SCL |

Servo power goes only into the PCA9685's green screw terminal, never through the Nano. Channels: 0 base, 1 shoulder, 2 elbow, 3 wrist.

## Test program

[`design/wrist-stage/arm_test/arm_test.ino`](design/wrist-stage/arm_test/arm_test.ino) drives all four joints over USB serial (115200 baud, no libraries needed). Commands start with the joint letter: `b` base, `s` shoulder, `e` elbow, `w` wrist. For example `s1300`, `e+`, `wo` (wrist off), or `o` for everything off. Outputs stay off at startup, and every move is slow and stepped.

## Calibration

The servo horns never land exactly on the design angles, so each joint gets an offset and a gain. They come from tape-measure heights of the shoulder, elbow, wrist and pen tip in three poses. In the last pose the wrist works as a level: the pen is set straight down and only the wrist pulse is read. The method and the numbers are in [`design/calibration/measurements.md`](design/calibration/measurements.md).

## Drawing

[`design/drawing/draw/draw.ino`](design/drawing/draw/draw.ino) does the inverse kinematics on the Nano and keeps the pen vertical. Lines are cut into 1 mm steps.

1. Put a sticky note with its center 166 mm (6 1/2 in) straight out from the turntable.
2. `h` hovers over the note. Lower the pen with `d` (1 mm) or `D` (5 mm) until it just touches the paper, then send `t` to save that height.
3. Draw:
   - `q` square
   - `c` circle
   - `s` star
   - `wHELLO` text: letters and numbers, up to 8 characters

`l` / `r` rotate the drawing 1°. `m` / `v` / `R` mirror, flip or quarter-turn the drawing. `o` turns every joint off.

Two settings make up for gear slack in the hobby servos: `k` (base gears, degrees) and `j` (pen lead toward/away from the base, mm, for the wrist servo). Tune them by drawing a circle with `c`: kinks mean too much, a squashed circle means too little.

## Copy a drawing

![A hand-drawn stick figure and Scribbot's copy](media/copy_demo.jpg)

A webcam (Logitech Brio 101) on the printed stand in [`design/camera-stand`](design/camera-stand) looks straight down at a sticky note. [`design/vision/copy_drawing.py`](design/vision/copy_drawing.py) finds the note in the picture, straightens it, thins the ink down to lines, and streams them to the arm over USB. It needs Python 3.11 or newer and the exact-pinned packages in [`requirements.txt`](requirements.txt) (`opencv-python`, `scikit-image`, `pyserial`, `imageio-ffmpeg`, `numpy`).

```bash
python -m pip install -r requirements.txt

python design/vision/copy_drawing.py --aim     # live view: tilt the camera until the note has a green outline
python design/vision/copy_drawing.py           # then: h, d until the pen touches, t, see, go
```

On a minimal Linux install, `opencv-python` may also need the OpenGL runtime
(`sudo apt-get install libgl1`); CI installs it.

`see` shows what it traced before anything moves; `go` draws it, scaled to fill the arm's note.

## Tests and CI

CI compiles every Arduino sketch for the Nano (`arduino:avr` 1.8.8) and runs the
Python tests under [`tests/`](tests) against the pinned dependencies. Locally:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

The tests cover the host-side vision helpers and serial protocol handling with
synthetic images and a fake arm connection. They do not touch the camera, the
Arduino or the servos.

## License

[MIT](LICENSE): designs, STLs and code are free to use, modify and share, with the copyright notice kept.
