import unittest

from app.ui_shell import VIEWS


class TestUiShell(unittest.TestCase):

    def test_navigation_contains_application_views(self):
        self.assertEqual(
            VIEWS,
            [
                "Import",
                "Vue d’ensemble",
                "Qualité",
                "Visualisations",
                "Experts",
                "Assistant",
            ],
        )


if __name__ == "__main__":
    unittest.main()
