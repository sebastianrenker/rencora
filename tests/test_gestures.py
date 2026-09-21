"""Tests for the gesture classification of the hand control (without webcam/mediapipe)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from actions.gesture_control import classify


class _LM:
    def __init__(self, x, y):
        self.x = x
        self.y = y


def _hand(index_up=False, middle_up=False, ring_up=False, pinky_up=False,
          pinch_index=False, pinch_middle=False):
    pts = {i: (0.5, 0.5) for i in range(21)}
    pts[0] = (0.5, 0.9)
    pts[6], pts[10], pts[14], pts[18] = (0.50, 0.5), (0.55, 0.5), (0.60, 0.5), (0.65, 0.5)
    pts[8], pts[12], pts[16], pts[20] = (0.50, 0.6), (0.55, 0.6), (0.60, 0.6), (0.65, 0.6)
    pts[4] = (0.20, 0.6)  # thumb far away -> no pinch
    if index_up:  pts[8] = (0.50, 0.3)
    if middle_up: pts[12] = (0.55, 0.3)
    if ring_up:   pts[16] = (0.60, 0.3)
    if pinky_up:  pts[20] = (0.65, 0.3)
    if pinch_index:  pts[4] = (pts[8][0] + 0.008, pts[8][1] + 0.008)
    if pinch_middle: pts[4] = (pts[12][0] + 0.008, pts[12][1] + 0.008)
    return [_LM(*pts[i]) for i in range(21)]


def test_move_index_only():
    assert classify(_hand(index_up=True)) == "move"


def test_left_click_pinch_index():
    assert classify(_hand(index_up=True, pinch_index=True)) == "left"


def test_right_click_pinch_middle():
    assert classify(_hand(pinch_middle=True)) == "right"


def test_scroll_two_fingers():
    assert classify(_hand(index_up=True, middle_up=True)) == "scroll"


def test_pause_open_palm():
    assert classify(_hand(index_up=True, middle_up=True, ring_up=True, pinky_up=True)) == "pause"


def test_idle_fist():
    assert classify(_hand()) == "idle"
