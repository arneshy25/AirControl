from unittest import TestCase

from aircontrol.controller import Command, Controller
from test_gestures import hand


class ControllerTests(TestCase):
    def setUp(self):
        self.controller = Controller()
        self.now = 0.0

    def frame(self, points, *, count=1, delay=0.03, volume=None):
        commands = []
        for _ in range(count):
            self.now += delay
            command = self.controller.update(points, self.now, (100, 200), volume=volume)
            if command:
                commands.append(command)
        return commands

    def arm(self):
        self.frame(hand(8))
        self.assertTrue(self.controller.arm())

    def test_preview_and_arming_gate(self):
        self.assertFalse(self.controller.arm())
        self.assertEqual(self.frame(hand(8), count=6), [])
        self.arm()
        self.assertEqual(self.frame(hand(8), count=2), [])
        self.assertEqual(self.frame(hand(8))[0].name, "move")

    def test_fist_and_tracking_loss_disarm_immediately(self):
        for lost in (hand(), None):
            with self.subTest(lost=lost is None):
                self.arm()
                self.frame(hand(8), count=3)
                self.assertEqual(self.frame(lost), [])
                self.assertFalse(self.controller.armed)
                self.assertEqual(self.frame(hand(8), count=5), [])

    def test_click_requires_confirmed_release(self):
        self.arm()
        pinch = hand(12, pinch=8)
        self.assertEqual(self.frame(pinch, count=3), [])
        self.frame(hand(8), count=2)
        self.assertEqual(self.frame(pinch), [])
        self.assertEqual(self.frame(hand(8), count=3), [Command("left_click")])
        self.assertEqual(self.frame(pinch, count=3), [])
        self.assertEqual(self.frame(hand(8, pinch=12), count=3), [Command("right_click")])

    def test_held_pinch_scrolls_vertically_without_clicking(self):
        self.arm()
        pinch = hand(12, pinch=8)
        self.assertEqual(self.frame(pinch, count=3), [])
        self.assertEqual(self.frame(pinch, delay=0.26), [])
        self.assertTrue(self.controller.index_pinch.scrolling)
        jitter = hand(12, pinch=8, offset=(0.003, -0.003))
        self.assertEqual(self.frame(jitter, count=3), [])
        up = hand(12, pinch=8, offset=(0.025, -0.08))
        events = self.frame(up, count=4)
        self.assertTrue(events)
        self.assertTrue(all(event.name == "scroll_pixels" and event.values[0] == 0
                            and event.values[1] > 0 for event in events))
        settling = self.frame(up, count=6)
        self.assertLessEqual(sum(event.values[1] for event in settling), 8)
        self.assertEqual(self.frame(up, count=10), [])
        down = hand(12, pinch=8, offset=(0.025, 0.07))
        self.assertLess(self.frame(down)[0].values[1], 0)
        self.assertEqual(self.frame(hand(12), count=4), [])

    def test_held_pinch_scrolls_horizontally_and_ignores_vertical_drift(self):
        self.arm()
        pinch = hand(12, pinch=8)
        self.frame(pinch, count=3)
        self.frame(pinch, delay=0.26)
        right = self.frame(hand(12, pinch=8, offset=(0.08, 0.02)))[0]
        left = self.frame(hand(12, pinch=8, offset=(-0.08, 0.12)))[0]
        self.assertEqual(right.name, "scroll_pixels")
        self.assertGreater(right.values[0], 0)
        self.assertLess(left.values[0], 0)
        self.assertEqual((right.values[1], left.values[1]), (0, 0))

    def test_long_pinch_without_movement_does_not_click(self):
        self.arm()
        self.frame(hand(12, pinch=8), count=3)
        self.assertEqual(self.frame(hand(12), count=4, delay=0.26), [])

    def test_pinch_cancels_on_tracking_loss_or_fist(self):
        for invalid in (None, hand()):
            with self.subTest(tracking_lost=invalid is None):
                self.arm()
                self.frame(hand(12, pinch=8), count=3)
                self.assertEqual(self.frame(invalid), [])
                self.assertEqual(self.frame(hand(12), count=3), [])
                self.assertIsNone(self.controller.index_pinch)

    def test_cursor_eases_back_after_pinch(self):
        self.arm()
        before = self.frame(hand(8), count=3)[0].values[0]
        pinch = hand(12, pinch=8)
        self.frame(pinch, count=3)
        self.frame(pinch, delay=0.26)
        moved_hand = hand(8, offset=(0.3, 0))
        after = self.frame(moved_hand, count=3)[0].values[0]
        self.assertGreater(after, before)
        self.assertLess(after - before, 18)

    def test_scroll_accumulates_and_reanchors(self):
        self.arm()
        self.assertEqual(self.frame(hand(8, 12), count=3), [])
        for shift in (-0.01, -0.02, -0.03):
            self.assertEqual(self.frame(hand(8, 12, offset=(0, shift))), [])
        self.assertEqual(self.frame(hand(8, 12, offset=(0, -0.04))), [Command("scroll", (1,))])
        self.frame(hand(8))
        self.assertEqual(self.frame(hand(8, 12, offset=(0, 0.2))), [])

    def test_app_switch_latches_until_open_pose_is_released(self):
        self.arm()
        open_hand = (8, 12, 16, 20)
        self.frame(hand(*open_hand), count=3)
        self.assertEqual(
            self.frame(hand(*open_hand, offset=(0.22, 0))), [Command("switch_app", (1,))]
        )
        self.assertEqual(self.frame(hand(*open_hand, offset=(-0.25, 0)), count=8), [])
        self.frame(hand(8), count=3)
        self.frame(hand(*open_hand), count=3)
        self.assertEqual(
            self.frame(hand(*open_hand, offset=(-0.22, 0))), [Command("switch_app", (-1,))]
        )

    def test_swipe_rejects_slow_and_diagonal_movements(self):
        self.arm()
        open_hand = (8, 12, 16, 20)
        self.frame(hand(*open_hand), count=3)
        self.assertEqual(self.frame(hand(*open_hand, offset=(0.21, 0.2))), [])
        self.assertEqual(self.frame(hand(*open_hand, offset=(0.21, 0)), delay=0.5), [])

    def test_volume_mode_anchors_without_clicking_or_jumping(self):
        self.arm()
        self.controller.toggle_mode()
        self.assertEqual(self.frame(hand(12, pinch=8), count=3), [])
        open_hand = hand(8, 12, 16, 20)
        self.assertEqual(self.frame(open_hand, count=3), [Command("read_volume")])
        self.assertEqual(self.frame(open_hand, volume=55), [])
        pinch = hand(8, 12, 16, 20, pinch=8)
        self.assertEqual(self.frame(pinch, volume=55), [Command("volume", (0,))])
        self.assertEqual(self.frame(open_hand, volume=55), [])
        self.assertEqual(self.frame(open_hand, delay=0.2, volume=55), [Command("volume", (55,))])
        self.assertEqual(self.frame(None), [])
        self.assertFalse(self.controller.armed)

    def test_mode_change_clears_pending_gesture(self):
        self.arm()
        pinch = hand(12, pinch=8)
        self.frame(pinch, count=2)
        self.controller.toggle_mode()
        self.controller.toggle_mode()
        self.assertEqual(self.frame(pinch, count=2), [])
        self.assertEqual(self.frame(hand(12), count=3), [])
