"""Open a visible Indie Hackers browser so the user can sign in once."""

from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Separate profile for branded Google Chrome; the old Playwright Chromium
# profile may have been created by a newer browser build.
PROFILE_DIR = ROOT / "data" / "chrome_profile"
SOURCE_URL = "https://www.indiehackers.com/products"
CHROME_BIN = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")


def main() -> None:
    if not CHROME_BIN.exists():
        raise FileNotFoundError(
            "Google Chrome was not found at /Applications/Google Chrome.app. "
            "Install the standard Google Chrome app, then rerun this script."
        )
    running = subprocess.run(
        ["pgrep", "-f", str(CHROME_BIN)], capture_output=True, text=True, check=False
    )
    if running.stdout.strip():
        raise RuntimeError(
            "Google Chrome is already running. Quit all Chrome windows with Command-Q, "
            "then rerun this script so it can open the isolated project profile."
        )
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    # Start ordinary Chrome without Playwright control so Google OAuth can be
    # completed by the user in a normal browser window. This is an isolated
    # project profile, not the user's everyday Chrome profile.
    subprocess.Popen(
        [
            str(CHROME_BIN),
            f"--user-data-dir={PROFILE_DIR}",
            "--new-window",
            SOURCE_URL,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    print("A separate Google Chrome profile was opened for this project.")
    print("Complete Google sign-in and confirm the Products directory is accessible.")
    input("Close that Chrome window completely, then press Enter here... ")
    print("Project browser profile is ready for Playwright.")


if __name__ == "__main__":
    main()
