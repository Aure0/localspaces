def derive_update_steps(project: dict) -> list[dict]:
    upd = project.get("update")
    if isinstance(upd, dict) and isinstance(upd.get("steps"), list):
        return [dict(s) for s in upd["steps"]]
    out = []
    all_steps = list(project.get("install", {}).get("steps", [])) + list(project.get("post_install", []))
    for step in all_steps:
        t = step.get("type")
        sid = step.get("id", t)
        if t == "git_clone":
            out.append({
                "id": f"maj-{sid}",
                "type": "command",
                "label": f"Mise à jour du dépôt {step['dest']}",
                "cmd": ["git", "-C", step["dest"], "pull", "--ff-only"],
                "timeout": 3600,
                "optional": True,
            })
        elif t == "pip_install":
            s = dict(step)
            s["id"] = f"maj-{sid}"
            s["label"] = f"{step.get('label') or 'pip install'} (mise à jour)"
            s["upgrade"] = True
            out.append(s)
        elif t in ("hf_download", "download"):
            s = dict(step)
            s["id"] = f"maj-{sid}"
            s["label"] = f"{step.get('label') or t} (vérification du cache)"
            out.append(s)
        elif t == "winget":
            out.append({
                "id": f"maj-{sid}",
                "type": "command",
                "label": f"Mise à jour winget {step.get('package_id')}",
                "cmd": ["winget", "upgrade", "--id", step["package_id"], "-e",
                        "--accept-package-agreements", "--accept-source-agreements"],
                "platform": step.get("platform", "windows"),
                "optional": True,
                "timeout": 3600,
            })
        elif t == "brew":
            out.append({
                "id": f"maj-{sid}",
                "type": "brew",
                "package": step["package"],
                "label": f"Mise à jour brew {step['package']}",
                "optional": True,
            })
    return out
