# SPDX-FileCopyrightText: 2026 CESNET z.s.p.o
# SPDX-License-Identifier: MIT

import json
from pathlib import Path

import typer
from oarepo_build_tools.diff_pyproject_to_pypi import diff_pyproject_to_pypi
from oarepo_build_tools.git import switch_branch
from oarepo_build_tools.logs import create_log_entry, populate_oarepo_app_changes, render_changelog_md
from oarepo_build_tools.python import (
    get_latest_oarepo_version,
    get_oarepo_app_version,
    set_pyproject_version,
    update_versions,
)
from oarepo_build_tools.upload_old_packages import upload_old_packages
from rich import print as rich_print

from .dependency_tree import build_dependency_tree

app = typer.Typer()


@app.callback()
def callback() -> None:
    """oarepo-app build tools."""


@app.command()
def setup(
    major_version: int = typer.Argument(
        default=14,
        help="Major version of oarepo (corresponds to the InvenioRDM major version).",
    ),
    oarepo_version: str | None = typer.Option(
        None,
        "--oarepo-version",
        help="Use this exact oarepo version instead of looking up the latest.",
    ),
    directory: str = typer.Option(
        ".",
        help="Repository directory to operate in.",
    ),
    upgrade_major_versions: bool = typer.Option(
        False,  # noqa: FBT003
        "--upgrade-major-versions",
        help="Upgrade major versions of oarepo dependencies.",
    ),
    bump_level: str = typer.Option(
        "auto",
        "--bump-level",
        help="Version bump level: 'auto' (from changelog, default), 'patch', 'minor', 'major', or 'keep' (no change).",
    ),
    rc: bool = typer.Option(
        False,  # noqa: FBT003
        "--rc",
        help="Append rc1 to the new version. With --bump-level keep, "
        "increments an existing RC counter instead (error if none).",
    ),
) -> None:
    """Set up the repository for the given oarepo major version."""
    if oarepo_version:
        latest_oarepo_version = oarepo_version
        rich_print(f"📦 Using supplied version: [bold green]{latest_oarepo_version}[/bold green]")
    else:
        rich_print(f"🔍 Searching for latest [bold]oarepo[/bold] [cyan]{major_version}.x[/cyan] release …")
        latest_oarepo_version = get_latest_oarepo_version(major_version)
        rich_print(f"📦 Latest version: [bold green]{latest_oarepo_version}[/bold green]")

    root = Path(directory).resolve()
    rich_print(f"🌿 Switching to branch [cyan]temporary-{latest_oarepo_version}[/cyan] …")
    switch_branch(root, f"temporary-{latest_oarepo_version}")
    rich_print("🔄 Updating dependency versions …")
    update_versions(root, upgrade_major_versions)
    create_log_entry(root)

    rich_print("🏷️  Computing [bold]oarepo-app[/bold] version …")
    oarepo_app_version = get_oarepo_app_version(
        root / "CHANGELOG.json",
        root / "pyproject.toml",
        bump_level=bump_level,
        rc=rc,
    )
    rich_print(f"  [dim]↳[/dim] version: [bold green]{oarepo_app_version}[/bold green]")
    set_pyproject_version(root / "pyproject.toml", oarepo_app_version)
    rich_print("  [dim]↳[/dim] ✅ updated [cyan]pyproject.toml[/cyan]")

    changelog = json.loads((root / "CHANGELOG.json").read_text(encoding="utf-8"))
    changelog[0]["version"] = oarepo_app_version
    # create_log_entry() records the oarepo-app version that was in uv.lock at
    # call time (i.e. the *old* pyproject.toml value).  Overwrite it with the
    # version we just computed, and fix previous_version to point at the
    # preceding entry's top-level version so the changelog renders correctly.
    if "oarepo-app" in changelog[0].get("packages", {}):
        pkg = changelog[0]["packages"]["oarepo-app"]
        pkg["version"] = oarepo_app_version
        if len(changelog) > 1:
            pkg["previous_version"] = changelog[1]["version"]
        else:
            pkg.pop("previous_version", None)
    rich_print("  [dim]\u21b3[/dim] Fetching [bold]oarepo-app[/bold] commit log …")
    populate_oarepo_app_changes(changelog[0], root)
    (root / "CHANGELOG.json").write_text(json.dumps(changelog, indent=2), encoding="utf-8")

    rich_print("[bold blue]📝[/bold blue] Rendering CHANGELOG.md …")
    render_changelog_md(changelog, root)
    rich_print("  [dim]↳[/dim] ✅ written to [cyan]CHANGELOG.md[/cyan]")


app.command()(upload_old_packages)
app.command()(build_dependency_tree)
app.command()(diff_pyproject_to_pypi)


def main() -> None:
    app()


if __name__ == "__main__":
    main()
