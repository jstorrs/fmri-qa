"""The installed distribution's version.

Mirrors `fmriqa.version`. It reads installed package metadata and needs
nothing else, so it stays a leaf module.
"""

from mrqa_scan_kit.versions import installed_version


def launcher_version() -> str:
    """Read the installed `fmri-qa-launcher` version; "unknown" from a bare tree."""
    return installed_version("fmri-qa-launcher")
