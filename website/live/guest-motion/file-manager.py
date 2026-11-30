# Give the live Tour files pin a direct request to its resident PCManFM.
from pathlib import Path

module = Path(
    "/usr/lib/docking/python/docking/platform/desktop/implementations/unix/targets.py"
)
source = module.read_text(encoding="utf-8")
imports = "import subprocess\n"
assert source.count(imports) == 1
source = source.replace(imports, "import socket\n" + imports)
anchor = "def open_uri(uri: str) -> bool:\n"
assert source.count(anchor) == 1
source = source.replace(
    anchor,
    anchor + '''    if uri == "file:///home/user/Tour%20files":
        # Send the fixed local request without starting a second GTK process.
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                client.settimeout(0.05)
                client.connect(GLib.get_user_runtime_dir() + "/pcmanfm-socket--7")
                client.sendall(b"/home/user\\n0\\n/home/user/Tour files\\n")
            return True
        except OSError:
            pass
''',
)
compile(source, str(module), "exec")
module.write_text(source, encoding="utf-8")
