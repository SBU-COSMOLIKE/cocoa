"""setup_pip.py runs pip without the retired NVIDIA index pypi.ngc.nvidia.com.

For install and download, when pip's extra indexes include that host, it sets
PIP_EXTRA_INDEX_URL to the other ones in its own environment. It then replaces itself
with python -m pip and the same arguments, so pip inherits the variable. Other indexes,
pip's configuration files and the calling shell stay as they are.
"""

import os
import sys
from urllib.parse import urlsplit


def is_ngc_index(url):
    try:
        parsed = urlsplit(url)
        host = parsed.hostname or ""
    except ValueError:
        return False
    return parsed.scheme in ("https", "http") and host.rstrip(".") == "pypi.ngc.nvidia.com"


def filter_extra_indexes(command):
    try:
        from pip._internal.commands import create_command

        indexes = create_command(command).parser.get_default_values().extra_index_urls
    except (ImportError, AttributeError):
        return

    keep = [url for url in indexes if not is_ngc_index(url)]
    if len(keep) != len(indexes):
        # " ".join gives "url1 url2". pip ignores an empty value, so `or " "` puts one
        # space when no URL is left. pip splits that space into an empty list.
        os.environ["PIP_EXTRA_INDEX_URL"] = " ".join(keep) or " "


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] in ("install", "download") and "--no-index" not in args:
        filter_extra_indexes(args[0])
    os.execv(sys.executable, [sys.executable, "-m", "pip", *args])
