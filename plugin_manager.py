from pathlib import Path
import importlib.util
import sys
import re

BASE_DIR = Path(__file__).parent
USERS_PLUGIN_DIR = BASE_DIR / "plugins" / "users"


def load_plugins(client, user_id):
    user_id = str(user_id)

    if not re.fullmatch(r"[0-9]+", user_id):
        raise ValueError("شناسه کاربر معتبر نیست")

    plugin_dir = USERS_PLUGIN_DIR / user_id
    plugin_dir.mkdir(parents=True, exist_ok=True)

    loaded = []

    for file in sorted(plugin_dir.glob("*.py")):
        if file.name.startswith("_"):
            continue

        name = f"user_plugin_{user_id}_{file.stem}"
        spec = importlib.util.spec_from_file_location(name, file)

        if spec is None or spec.loader is None:
            print(f"افزونه قابل بارگذاری نیست: {file.name}")
            continue

        try:
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            spec.loader.exec_module(module)

            setup = getattr(module, "setup", None)
            if not callable(setup):
                raise ValueError("تابع setup در افزونه وجود ندارد")

            setup(client)
            loaded.append(file.name)
            print(f"افزونه کاربر {user_id} فعال شد: {file.name}")

        except Exception as error:
            sys.modules.pop(name, None)
            print(f"خطا در افزونه {file.name}: {error!r}")

    return loaded
