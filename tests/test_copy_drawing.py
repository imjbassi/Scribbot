"""Host-side tests for design/vision/copy_drawing.py.

No camera, Arduino or servo is touched: images are synthetic and the arm
connection is replaced with a scripted fake.
"""
import contextlib

import cv2
import numpy as np
import pytest

import copy_drawing


def synthetic_note():
    """A bright square note on a dark table, with a two-segment dark doodle."""
    img = np.full((600, 800, 3), 140, np.uint8)
    cv2.rectangle(img, (200, 100), (500, 400), (235, 240, 245), -1)
    cv2.line(img, (280, 250), (420, 250), (20, 20, 20), 8)
    cv2.line(img, (420, 250), (420, 330), (20, 20, 20), 8)
    return img


# ---------- geometry and skeleton helpers ----------

def test_order_corners_returns_tl_tr_br_bl():
    pts = np.array([[10, 10], [0, 0], [0, 10], [10, 0]], np.float32)
    ordered = copy_drawing.order_corners(pts)
    assert ordered.tolist() == [[0.0, 0.0], [10.0, 0.0], [10.0, 10.0], [0.0, 10.0]]


def test_trace_paths_walks_a_line_and_drops_short_specks():
    skel = np.zeros((20, 50), bool)
    skel[10, 5:35] = True
    paths = copy_drawing.trace_paths(skel)
    assert len(paths) == 1
    assert len(paths[0]) == 30
    assert {tuple(p) for p in paths[0]} == {(float(x), 10.0) for x in range(5, 35)}

    speck = np.zeros((20, 50), bool)
    speck[10, 5:10] = True
    assert copy_drawing.trace_paths(speck) == []


def test_simplify_collapses_a_straight_line_to_two_points():
    line = np.array([[x, 10] for x in range(5, 35)], np.float32)
    out = copy_drawing.simplify([line])
    assert len(out) == 1
    assert len(out[0]) == 2


def test_order_paths_starts_near_origin_and_flips_if_needed():
    far = np.array([[10, 0], [20, 0]], np.float32)
    near = np.array([[5, 0], [1, 0]], np.float32)  # nearest end is [1, 0]
    out = copy_drawing.order_paths([far, near])
    assert np.allclose(out[0], near[::-1])
    assert np.allclose(out[1], far)


# ---------- note finding and tracing ----------

def test_find_note_on_synthetic_photo():
    cv2.setRNGSeed(0)
    corners = copy_drawing.find_note(synthetic_note())
    assert corners is not None
    expected = np.array([[200, 100], [500, 100], [500, 400], [200, 400]], np.float32)
    assert np.allclose(corners, expected, atol=8)


def test_trace_scales_doodle_to_configured_draw_size():
    cv2.setRNGSeed(0)
    strokes, preview = copy_drawing.trace(synthetic_note())
    assert preview.shape == (600, 2000, 3)
    assert len(strokes) >= 1
    assert sum(len(s) for s in strokes) >= 2
    for stroke in strokes:
        assert stroke.ndim == 2 and stroke.shape[1] == 2
        # The drawing is scaled to fill DRAW_MM, i.e. +/- 25 mm around its center.
        assert np.all(np.abs(stroke) <= copy_drawing.DRAW_MM / 2 + 0.01)


def test_trace_without_a_note_returns_no_strokes():
    blank = np.full((300, 400, 3), 128, np.uint8)
    strokes, preview = copy_drawing.trace(blank)
    assert strokes == []
    assert preview.shape == blank.shape


# ---------- camera grab ----------

class FakeCapture:
    def __init__(self, results):
        self.results = list(results)
        self.released = False

    def read(self):
        return self.results.pop(0)

    def release(self):
        self.released = True


def test_grab_keeps_the_last_good_frame_when_reads_fail(monkeypatch):
    frame = np.zeros((4, 4, 3), np.uint8)
    # The first reads fail, one succeeds, then the final reads fail again.
    # The old code only checked the last read and exited.
    results = [(False, None)] * 5 + [(True, frame)] + [(False, None)] * 24
    cap = FakeCapture(results)
    monkeypatch.setattr(copy_drawing, "open_camera", lambda camera: cap)
    monkeypatch.setattr(copy_drawing, "quiet", contextlib.nullcontext)

    assert copy_drawing.grab(0, None) is frame
    assert cap.released is True


def test_grab_exits_when_every_read_fails(monkeypatch):
    cap = FakeCapture([(False, None)] * 30)
    monkeypatch.setattr(copy_drawing, "open_camera", lambda camera: cap)
    monkeypatch.setattr(copy_drawing, "quiet", contextlib.nullcontext)

    with pytest.raises(SystemExit):
        copy_drawing.grab(0, None)
    assert cap.released is True


# ---------- arm protocol ----------

class FakeSerial:
    def __init__(self, lines):
        self.lines = list(lines)
        self.written = []

    def write(self, data):
        self.written.append(data)

    def readline(self):
        return self.lines.pop(0) if self.lines else b""


def make_arm(lines=()):
    arm = object.__new__(copy_drawing.Arm)  # skip __init__: no serial port
    arm.s = FakeSerial(lines)
    return arm


def test_arm_step_returns_true_on_ok():
    arm = make_arm([b"starting\n", b"ok\n"])
    assert arm.step("M0 0") is True
    assert arm.s.written == [b"M0 0\n"]


def test_arm_step_returns_false_on_err():
    arm = make_arm([b"err\n"])
    assert arm.step("L1 1") is False


def make_draw_arm(fail_on=None):
    arm = object.__new__(copy_drawing.Arm)
    calls = []

    def step(cmd, timeout=30):
        calls.append(cmd)
        return cmd != fail_on

    arm.step = step
    return arm, calls


def test_arm_draw_finishes_successful_strokes_with_E(capsys):
    arm, calls = make_draw_arm()
    strokes = [np.array([[0, 0], [1, 1], [2, 2]], float)]
    arm.draw(strokes)
    assert calls == ["M0.0 0.0", "L1.0 1.0", "L2.0 2.0", "E"]
    assert "Done." in capsys.readouterr().out


def test_arm_draw_sends_E_after_a_failed_stroke(capsys):
    arm, calls = make_draw_arm(fail_on="L2.0 2.0")
    strokes = [np.array([[0, 0], [1, 1], [2, 2]], float)]
    arm.draw(strokes)
    assert calls == ["M0.0 0.0", "L1.0 1.0", "L2.0 2.0", "E"]
    assert "Stopped early" in capsys.readouterr().out
