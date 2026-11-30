import runpy
import sys

import gradio as gr

PORT = sys.argv[1] if len(sys.argv) > 1 else "7865"
WEBUI = sys.argv[2] if len(sys.argv) > 2 else "webui.py"

_orig_launch = gr.Blocks.launch


def _launch_loopback(self, *args, **kwargs):
    kwargs["server_name"] = "127.0.0.1"
    kwargs["inbrowser"] = False
    return _orig_launch(self, *args, **kwargs)


gr.Blocks.launch = _launch_loopback

sys.argv = [WEBUI, "--port", PORT, "--noautoopen"]
print(f"[rvc] Lancement de {WEBUI} sur http://127.0.0.1:{PORT} (boucle locale forcée)", flush=True)
runpy.run_path(WEBUI, run_name="__main__")
