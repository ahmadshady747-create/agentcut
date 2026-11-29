"""Round 15 (AgentCut v5.3.0) verification tests:
- Real English verb & -ly adverb filtering in _extract_clean_english_tags (zero Repair_Bridge, Bacteria_Cut, Doubles_Infrastructure, Cracks_Automatically)
- Word-boundary (\b) matching for ASCII icon keywords in _pick_icon (AI never matches inside repair/rain/brain/train, while standalone AI still matches robot)
"""
from __future__ import annotations

import unittest

import agentcut
from agentcut.autopilot import _extract_clean_english_tags
from agentcut.director_browser import _pick_icon, script_to_spec


class TestV530EnglishVerbAdverbFiltering(unittest.TestCase):
    def test_concrete_script_eliminates_verbs_adverbs_and_robot_icon(self) -> None:
        conc = (
            "How does self-healing concrete repair bridge cracks automatically?\n\n"
            "Dormant limestone bacteria cut crack leakage from 80% in bare cement to 12% after rain exposure.\n\n"
            "Lab trials began in 2006 and by 2024 highway bridges tested living mortar.\n\n"
            "Bio-engineered stone doubles infrastructure lifespan."
        )
        spec = script_to_spec(conc)
        # Scene 1 must NOT pick robot (from 'ai' inside 'repair')
        self.assertNotEqual(spec["scenes"][0]["icon"], "robot")
        self.assertIn(spec["scenes"][0]["icon"], ("bridge", "shield"))

        tags = _extract_clean_english_tags(spec)
        for good in (
            "Self-healing_Concrete",
            "Bridge_Cracks",
            "Crack_Leakage",
            "Bare_Cement",
            "Rain_Exposure",
            "Lab_Trials",
            "Highway_Bridges",
            "Bio-engineered_Stone",
            "Infrastructure_Lifespan",
        ):
            self.assertIn(good, tags)
        for bad in (
            "Repair_Bridge",
            "Bacteria_Cut",
            "Doubles_Infrastructure",
            "Cracks_Automatically",
            "Trials_Began",
            "Bridges_Tested",
        ):
            self.assertNotIn(bad, tags)


class TestV530WordBoundaryIconMatching(unittest.TestCase):
    def test_ai_keyword_never_matches_substrings_but_matches_standalone_ai(self) -> None:
        for word in ("repair", "rain", "brain", "train", "maintain", "container"):
            icon = _pick_icon(f"How does {word} work smoothly?", 0, set())
            self.assertNotEqual(icon, "robot", f"'{word}' falsely matched robot via 'AI' substring")

        # Standalone 'AI' still matches robot accurately
        self.assertEqual(_pick_icon("Modern AI models process video quickly.", 0, set()), "robot")

    def test_version_is_530(self) -> None:
        self.assertGreaterEqual(tuple(int(x) for x in agentcut.__version__.split(".")[:2]), (5, 3))


if __name__ == "__main__":
    unittest.main()
