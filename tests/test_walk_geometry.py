"""Matrix and rectangle arithmetic, checked on its own so a walker failure is
never ambiguous about which layer is wrong."""

from ipi_sanitizer.walk.geometry import IDENTITY, Matrix, Rect


def test_identity_leaves_a_point_alone() -> None:
    assert IDENTITY.apply(72.0, 700.0) == (72.0, 700.0)


def test_translation_moves_a_point() -> None:
    assert Matrix(e=10.0, f=-5.0).apply(1.0, 2.0) == (11.0, -3.0)


def test_inner_transform_is_applied_before_the_outer_one() -> None:
    scale = Matrix(a=2.0, d=2.0)
    shift = Matrix(e=100.0, f=0.0)
    # Scale first, then shift: the shift is not itself doubled.
    assert scale.then(shift).apply(1.0, 1.0) == (102.0, 2.0)


def test_vertical_scale_reports_height_of_a_unit() -> None:
    assert Matrix(a=3.0, d=4.0).vertical_scale == 4.0


def test_rectangle_accepts_corners_in_any_order() -> None:
    assert Rect.around(100.0, 200.0, 0.0, 50.0) == Rect(0.0, 50.0, 100.0, 200.0)


def test_intersection_of_disjoint_rectangles_is_none() -> None:
    assert Rect(0, 0, 10, 10).intersection(Rect(20, 20, 30, 30)) is None


def test_intersection_keeps_the_overlap() -> None:
    overlap = Rect(0, 0, 10, 10).intersection(Rect(5, 5, 30, 30))
    assert overlap == Rect(5, 5, 10, 10)


def test_a_point_outside_the_rectangle_is_not_contained() -> None:
    assert not Rect(0, 0, 100, 100).contains(72.0, 700.0)
