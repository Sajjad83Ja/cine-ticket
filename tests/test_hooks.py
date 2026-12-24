import importlib.util, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
protect = load("protect_paths", ".claude/hooks/protect_paths.py")
block = load("block_dangerous", ".claude/hooks/block_dangerous.py")
validate = load("validate", "orchestrator/validate.py")

class ProtectPaths(unittest.TestCase):
    def test_blocks_env_and_secrets(self):
        for p in [".env", "apps/api/.env.production", "certs/server.pem",
                  "keys/id_rsa", ".git/config", "secrets/token.txt",
                  r"C:\proj\.env", "config/credentials.json"]:
            self.assertIsNotNone(protect.blocked_reason(p), p)
    def test_allows_normal_and_example(self):
        for p in ["apps/web/src/App.tsx", ".env.example", "docs/requirements.md",
                  "orchestrator/state.json", None, ""]:
            self.assertIsNone(protect.blocked_reason(p), p)

class BlockDangerous(unittest.TestCase):
    def test_blocks_destructive(self):
        for c in ["git push --force origin main", "git push -f", "git reset --hard HEAD~1",
                  "rm -rf apps", "rm -fr .", "boxd machine remove myvm -y",
                  "boxd m rm myvm --confirm", "boxd machine remove --self",
                  "boxd auth keys create deploy"]:
            self.assertIsNotNone(block.blocked_reason(c), c)
    def test_allows_normal(self):
        for c in ["git push origin build/shop", "git status", "rm file.txt",
                  "boxd machine list --json", "boxd machine exec myvm -- ls",
                  "npm run build", None, ""]:
            self.assertIsNone(block.blocked_reason(c), c)
    def test_boxd_remove_with_approval_marker(self):
        self.assertIsNone(block.blocked_reason("boxd machine remove myvm -y", approved="myvm"))
        self.assertIsNotNone(block.blocked_reason("boxd machine remove other -y", approved="myvm"))

class Validate(unittest.TestCase):
    def test_repo_validates_clean(self):
        self.assertEqual(validate.validate(ROOT), [])

if __name__ == "__main__":
    unittest.main()
