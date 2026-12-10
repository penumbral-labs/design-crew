"""The plugin files point at the skill, so an agent that installs the repository as a plugin finds it."""

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read_json(relative):
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


class PluginTest(unittest.TestCase):
    def test_catalog_lists_one_plugin_holding_the_skill(self):
        plugins = read_json(".cursor-plugin/marketplace.json")["plugins"]
        self.assertEqual(len(plugins), 1)
        plugin_root = (ROOT / plugins[0]["source"]).resolve()
        skills = (plugin_root / plugins[0]["skills"]).resolve()
        self.assertTrue((skills / "design-router" / "SKILL.md").is_file())
        self.assertEqual([path.parent.name for path in skills.glob("*/SKILL.md")], ["design-router"])

    def test_catalog_names_the_plugin_as_its_manifest_does(self):
        plugins = read_json(".cursor-plugin/marketplace.json")["plugins"]
        self.assertEqual(plugins[0]["name"], read_json("plugin.json")["name"])


if __name__ == "__main__":
    unittest.main()
