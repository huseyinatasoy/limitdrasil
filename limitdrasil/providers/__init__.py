import importlib.util
import sys
import traceback

from .base import Limit, Provider, ProviderError  # noqa: F401  (plugin API)
from .amp import Amp
from .antigravity import Antigravity
from .claude import Claude
from .codex import Codex
from .copilot import Copilot
from .grok import Grok
from .jetbrains import JetBrains
from .kiro import Kiro
from .muse import Muse


def load_providers(plugin_dir):
    """Built-in providers plus every PROVIDER found in the user's plugin folder."""
    providers = [Claude(), Codex(), Copilot(), Antigravity(), Grok(), JetBrains(), Amp(), Kiro(), Muse()]
    for path in sorted(plugin_dir.glob("*.py")):
        try:
            spec = importlib.util.spec_from_file_location("limitdrasil_plugin_" + path.stem, path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            providers.append(module.PROVIDER)
        except Exception:
            if sys.stderr:
                print(f"Plugin {path.name} was skipped:", file=sys.stderr)
                traceback.print_exc()
    return providers
