from unittest import TestCase

from aircontrol.gestures import CursorSmoother, Debouncer, Smoother, classify, pinch_ratio, screen_point


def hand(*extended, offset=(0.0, 0.0), pinch=None):
    """Build an upright landmark fixture in normalized camera coordinates."""
    points = [(0.5, 0.73)] * 21
    points[0], points[9], points[4] = (0.5, 0.78), (0.5, 0.52), (0.25, 0.58)
    for tip, x in zip((8, 12, 16, 20), (0.42, 0.5, 0.57, 0.65)):
        points[tip - 2] = (x, 0.47)
        points[tip] = (x, 0.29 if tip in extended else 0.61)
    if pinch is not None:
        points[4] = points[pinch]
    dx, dy = offset
    return [(x + dx, y + dy) for x, y in points]


class GestureTests(TestCase):
    def test_debounce(self):
        debounce = Debouncer(3)
        self.assertEqual(debounce.update("move"), ("idle", False))
        self.assertEqual(debounce.update("move"), ("idle", False))
        self.assertEqual(debounce.update("move"), ("move", True))
        self.assertEqual(debounce.update("move"), ("move", False))

    def test_smoothing(self):
        smoother = Smoother(0.25)
        self.assertEqual(smoother.update((0, 0)), (0, 0))
        self.assertEqual(smoother.update((100, 40)), (25, 10))
        smoother.reset()
        self.assertEqual(smoother.update((5, 5)), (5, 5))

    def test_mapping(self):
        self.assertEqual(screen_point((0, 0), 100, 200), (0, 0))
        self.assertEqual(screen_point((1, 1), 100, 200), (99, 199))

    def test_cursor_smoothing_dampens_jitter_but_follows_fast_motion(self):
        cursor = CursorSmoother(0.25)
        cursor.update((0.5, 0.5), 0)
        jitter_x, _ = cursor.update((0.506, 0.5), 1 / 30)
        fast_x, _ = cursor.update((0.72, 0.5), 2 / 30)
        self.assertAlmostEqual(jitter_x, 0.5015)
        self.assertGreater(fast_x, 0.65)

    def test_fist(self):
        self.assertEqual(classify([(0, 0)] * 21), "pause")

    def test_move(self):
        self.assertEqual(classify(hand(8)), "move")

    def test_pointer_gestures(self):
        fixtures = (
            (hand(8, 12), "scroll"),
            (hand(8, 12, 16, 20), "open"),
            (hand(12, pinch=8), "left_click"),
            (hand(8, pinch=12), "right_click"),
        )
        for points, expected in fixtures:
            with self.subTest(gesture=expected):
                self.assertEqual(classify(points), expected)

    def test_pinch_hysteresis_and_aspect_ratio(self):
        points = hand(8, pinch=8)
        points[4] = (points[8][0] + 0.075, points[8][1])
        self.assertEqual(classify(points), "move")
        self.assertEqual(classify(points, previous="left_click"), "left_click")
        self.assertEqual(classify(points, aspect=2, previous="left_click"), "move")
        self.assertAlmostEqual(pinch_ratio(points, aspect=2), 2 * pinch_ratio(points))

    def test_fist_overrides_pinch(self):
        self.assertEqual(classify(hand(pinch=8)), "pause")
