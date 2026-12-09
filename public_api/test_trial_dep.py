from django.test import SimpleTestCase


class TrialDependencyTest(SimpleTestCase):
    """Fork trial only: passes only when s2sphere is installed."""

    def test_s2sphere_installed(self):
        import s2sphere  # noqa: F401
