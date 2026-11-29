"""Update Docker Hub image digests in the GitOps overlay."""

import argparse
import json
import re
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--registry-user", required=True)
    parser.add_argument("--inventory", required=True)
    parser.add_argument("--orders")
    parser.add_argument("--frontend")
    args = parser.parse_args()

    if not re.fullmatch(r"[a-z0-9]+(?:[._-][a-z0-9]+)*", args.registry_user):
        parser.error("Expected a Docker Hub namespace in --registry-user")

    manifest = json.loads(args.manifest.read_text())
    images = {image["name"]: image for image in manifest.get("images", [])}
    for component in ("inventory", "orders", "frontend"):
        name = f"workshop-{component}"
        digest = getattr(args, component)
        if not digest:
            if name not in images:
                parser.error(f"The first deployment requires --{component}")
            continue
        if not re.fullmatch(r"sha256:[a-f0-9]{64}", digest):
            parser.error(f"Invalid {component} image digest")
        images[name] = {
            "name": name,
            "newName": f"docker.io/{args.registry_user}/{name}",
            "digest": digest,
        }

    manifest["images"] = list(images.values())
    args.manifest.write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    main()
