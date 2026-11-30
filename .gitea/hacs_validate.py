#!/usr/bin/env python3
"""Run the pinned HACS validators on the checkout using public Gitea metadata."""

import asyncio
import json
import logging
import os
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import quote

import aiohttp
from custom_components.hacs.base import HacsBase
from custom_components.hacs.repositories.base import HacsManifest
from custom_components.hacs.repositories.integration import HacsIntegrationRepository
from custom_components.hacs.repositories.plugin import HacsPluginRepository
from custom_components.hacs.utils.validate import HACS_MANIFEST_JSON_SCHEMA
from custom_components.hacs.validate.manager import ValidationManager

GITEA_API = "https://gitea.loehmann.synology.me/api/v1"
INFO_FILES = {"readme", "readme.md", "info", "info.md"}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def regular(path):
    return path.is_file() and not any(part.is_symlink() for part in (path, *path.parents))


class LocalFiles:
    """Supply the validator reads that otherwise come from GitHub."""

    async def get_hacs_json_raw(self, *, version):
        return read_json(Path("hacs.json"))

    async def get_integration_manifest(self, *, version):
        return self.integration_manifest

    async def async_get_info_file_contents(self, *, version):
        return info_file_contents()


def info_file_contents():
    for path in sorted(Path().iterdir()):
        if path.name.lower() in INFO_FILES and regular(path):
            return path.read_text(encoding="utf-8")
    return ""


class LocalPlugin(LocalFiles, HacsPluginRepository):
    pass


class LocalIntegration(LocalFiles, HacsIntegrationRepository):
    pass


def prepare_repository(repo, metadata):
    for key in ("archived", "description", "has_issues", "topics"):
        setattr(repo.data, key, metadata[key])
    if metadata["private"]:
        raise RuntimeError("HACS requires a public repository")
    if not regular(Path("LICENSE")) or Path("LICENSE").read_text(encoding="utf-8").splitlines()[
        :1
    ] != ["MIT License"]:
        raise RuntimeError("Expected the checked-out MIT license")
    repo.repository_object = SimpleNamespace(
        attributes={"license": {"spdx_id": "MIT", "name": "MIT License"}}
    )
    repo.ref = "checkout"

    if not regular(Path("hacs.json")):
        raise RuntimeError("The checkout has no hacs.json")
    repo.repository_manifest = HacsManifest.from_dict(
        HACS_MANIFEST_JSON_SCHEMA(read_json(Path("hacs.json")))
    )
    files = [path for path in Path().iterdir() if regular(path)]

    if repo.data.category == "plugin":
        files.extend(path for path in Path("dist").glob("*") if regular(path))
    else:
        manifests = (
            [Path("manifest.json")]
            if repo.repository_manifest.content_in_root
            else sorted(Path("custom_components").glob("*/manifest.json"))
        )
        if len(manifests) != 1 or not regular(manifests[0]):
            raise RuntimeError("Expected exactly one integration manifest in the checkout")
        manifest = manifests[0]
        repo.integration_manifest = read_json(manifest)
        repo.data.domain = repo.integration_manifest.get("domain")
        if manifest.parent != Path() and repo.data.domain != manifest.parent.name:
            raise RuntimeError("Integration domain does not match its directory name")
        repo.content.path.remote = manifest.parent.as_posix()
        files.extend(
            path for path in (manifest, manifest.parent / "brand/icon.png") if regular(path)
        )

    repo.treefiles = [path.as_posix() for path in files]
    repo.tree = [SimpleNamespace(filename=path.name, full_path=path.as_posix()) for path in files]
    if repo.data.category == "plugin":
        # HACS resolves the installable JS from hacs.json, the root or dist/.
        repo.update_filenames()
        if repo.content.path.remote is None:
            raise RuntimeError("HACS could not resolve the plugin JavaScript in the checkout")


async def main():
    full_name = os.environ["GITHUB_REPOSITORY"]
    owner, name = (quote(part, safe="") for part in full_name.split("/", 1))
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20)) as session:
        async with session.get(f"{GITEA_API}/repos/{owner}/{name}") as response:
            response.raise_for_status()
            metadata = await response.json()

        hacs = HacsBase()
        hacs.system.action = True
        hacs.session = session
        repo_type = {"plugin": LocalPlugin, "integration": LocalIntegration}
        repo = repo_type[os.environ["HACS_CATEGORY"]](hacs=hacs, full_name=full_name)
        prepare_repository(repo, metadata)
        await ValidationManager(hacs=hacs, hass=None).async_run_repository_checks(repo)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    asyncio.run(main())
