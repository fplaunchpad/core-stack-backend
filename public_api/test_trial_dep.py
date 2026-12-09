from django.test import SimpleTestCase


class TrialDependencyTest(SimpleTestCase):
    """Fork trial only: passes only when unidecode is installed."""

    def test_unidecode_installed(self):
        from unidecode import unidecode

        self.assertEqual(unidecode("café"), "cafe")
